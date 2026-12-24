use std::io::ErrorKind;
use std::time::Duration;

use tokio::io::AsyncRead;
use tokio::sync::broadcast;
use tokio::sync::mpsc::{self, error::TrySendError};
use tokio::sync::oneshot;
use tokio::sync::watch;
use tokio::time::{Instant, sleep_until};
use wdt_crypto::TransportCipher;
use wdt_protocol::{
    ControlMessage, ErrorCode, MalformedControlMessage, ProtocolLimits, ReceivedControlMessage, Record, SessionKind,
    UuidIdentifier,
};

use crate::session_writer::PriorityClose;
use crate::{
    Admission, AdmissionPermit, ConnectionPurpose, FrameFailure, FrameReader, GracefulClose, RecordCodec,
    RecordWithdrawal, SessionActivity, SessionBinding, SessionEndReason, SessionGuard, SessionInbound,
    TransportFailure, TrustRevocation, WriterCommand,
};

const READING_AFTER_WRITER_FAILURE: Duration = Duration::from_secs(5);

#[derive(bon::Builder)]
pub(crate) struct SessionReader<Source> {
    frames: FrameReader<Source>,
    cipher: TransportCipher,
    guard: SessionGuard,
    purpose: ConnectionPurpose,
    inbound: mpsc::Sender<SessionInbound>,
    writer: mpsc::Sender<WriterCommand>,
    priority_close: watch::Sender<Option<PriorityClose>>,
    activity: watch::Receiver<SessionActivity>,
    writer_failure: watch::Receiver<Option<TransportFailure>>,
    revocations: broadcast::Receiver<TrustRevocation>,
    withdrawal: RecordWithdrawal,
    refusal: Option<ErrorCode>,
    admission_permit: Option<AdmissionPermit>,
    #[builder(skip = Instant::now())]
    last_record_at: Instant,
    #[builder(skip)]
    writer_failure_end: Option<(Instant, SessionEndReason)>,
}

impl<Source: AsyncRead + Unpin + Send> SessionReader<Source> {
    pub(crate) async fn run(mut self, end: oneshot::Sender<SessionEndReason>) {
        let reason = self.read_until_end().await;
        self.guard.binding().release_registration();
        drop(self.admission_permit.take());
        self.close_writer(&reason);
        PriorityClose::AfterQueued.request(&self.priority_close);
        let is_drained = !matches!(reason, SessionEndReason::Failed(_));
        drop(self.inbound);
        let _ = end.send(reason);
        if is_drained {
            GracefulClose::drain_until_peer_closes(self.frames.source_mut()).await;
        }
    }

    fn close_writer(&self, reason: &SessionEndReason) {
        let is_queued = match reason {
            SessionEndReason::ClosedLocally if self.withdrawal.is_close_requested() => {
                PriorityClose::Finish.request(&self.priority_close);
                return;
            }
            SessionEndReason::Failed(_) => false,
            SessionEndReason::RefusedLocally(ErrorCode::UntrustedPeer) => {
                if let Ok(record) = RecordCodec::error_record(ErrorCode::UntrustedPeer) {
                    PriorityClose::Refuse(record).request(&self.priority_close);
                }
                return;
            }
            SessionEndReason::RefusedLocally(code) => {
                RecordCodec::error_record(*code)
                    .is_ok_and(|record| self.writer.try_send(WriterCommand::Send(record)).is_ok())
                    && self.writer.try_send(WriterCommand::Finish).is_ok()
            }
            _ => self.writer.try_send(WriterCommand::Finish).is_ok(),
        };
        if !is_queued {
            PriorityClose::Abort.request(&self.priority_close);
        }
    }

    async fn read_until_end(&mut self) -> SessionEndReason {
        let allowed_lengths =
            ProtocolLimits::MINIMUM_TRANSPORT_FRAME_BYTES..=ProtocolLimits::MAXIMUM_TRANSPORT_FRAME_BYTES;
        loop {
            if let Some(code) = self.refusal {
                return SessionEndReason::RefusedLocally(code);
            }
            self.note_writer_failure();
            if let Some(reason) = self.withdrawal.reason() {
                return reason;
            }
            let deadline = self.next_deadline();
            let silence_deadline = self.last_record_at + self.activity.borrow().silence_timeout();
            tokio::select! {
                biased;
                reason = self.withdrawal.occurred(&mut self.revocations) => return reason,
                reason = Self::reached(deadline) => return self.withdrawal.reason().unwrap_or(reason),
                () = self.guard.binding().pairing_finished() => return SessionEndReason::PairingFinished,
                _ = Self::writer_failed(&mut self.writer_failure), if self.writer_failure_end.is_none() => {}
                frame = self.frames.next_frame(&allowed_lengths) => match frame {
                    Ok(frame) => {
                        if let Some(reason) = self.handle_frame(&frame).await {
                            return reason;
                        }
                    }
                    Err(failure) => return Self::reason_of(failure),
                },
                () = sleep_until(silence_deadline) => return SessionEndReason::Failed(TransportFailure::SilenceTimeout),
                changed = self.activity.changed() => {
                    if changed.is_err() {
                        return SessionEndReason::ClosedLocally;
                    }
                }
            }
        }
    }

    fn note_writer_failure(&mut self) {
        if self.writer_failure_end.is_none()
            && let Some(failure) = *self.writer_failure.borrow()
        {
            let reading_ends_at = Instant::now() + READING_AFTER_WRITER_FAILURE;
            self.writer_failure_end = Some((reading_ends_at, SessionEndReason::Failed(failure)));
        }
    }

    fn reason_to_end_now(&self) -> Option<SessionEndReason> {
        let overdue = || {
            self.next_deadline()
                .filter(|(passes_at, _)| Instant::now() >= *passes_at)
                .map(|(_, reason)| reason)
        };
        self.withdrawal.reason().or_else(overdue)
    }

    fn next_deadline(&self) -> Option<(Instant, SessionEndReason)> {
        self.guard
            .closing_deadline()
            .into_iter()
            .chain(self.writer_failure_end.clone())
            .min_by_key(|(passes_at, _)| *passes_at)
    }

    async fn reached(deadline: Option<(Instant, SessionEndReason)>) -> SessionEndReason {
        match deadline {
            Some((passes_at, reason)) => {
                sleep_until(passes_at).await;
                reason
            }
            None => std::future::pending().await,
        }
    }

    async fn own_side_ended(
        binding: &SessionBinding,
        writer_failure: &mut watch::Receiver<Option<TransportFailure>>,
    ) -> SessionEndReason {
        tokio::select! {
            biased;
            () = binding.pairing_finished() => SessionEndReason::PairingFinished,
            failure = Self::writer_failed(writer_failure) => SessionEndReason::Failed(failure),
        }
    }

    async fn writer_failed(writer_failure: &mut watch::Receiver<Option<TransportFailure>>) -> TransportFailure {
        let failure = writer_failure
            .wait_for(Option::is_some)
            .await
            .ok()
            .and_then(|failure| *failure);
        match failure {
            Some(failure) => failure,
            None => std::future::pending().await,
        }
    }

    fn reason_of(failure: FrameFailure) -> SessionEndReason {
        match failure {
            FrameFailure::LengthRejected => SessionEndReason::Failed(TransportFailure::ProtocolViolation),
            FrameFailure::Io(error) if error.kind() == ErrorKind::UnexpectedEof => SessionEndReason::PeerClosed,
            FrameFailure::Io(error) => SessionEndReason::Failed(TransportFailure::from_error_kind(error.kind())),
        }
    }

    async fn handle_frame(&mut self, frame: &[u8]) -> Option<SessionEndReason> {
        self.last_record_at = Instant::now();
        let violation = || Some(SessionEndReason::Failed(TransportFailure::ProtocolViolation));
        let Ok(record) = RecordCodec::open(&mut self.cipher, frame) else {
            return violation();
        };
        if let Some(reason) = self.reason_to_end_now() {
            return Some(reason);
        }
        match record {
            Record::Ping => {
                let _ = self.writer.try_send(WriterCommand::Send(Record::Pong));
                None
            }
            Record::Pong => None,
            Record::ControlMessage { body } => self.handle_control_message(&body).await,
            data_record => {
                if data_record.is_allowed_on(self.session_kind()) {
                    self.deliver(SessionInbound::Record(data_record)).await
                } else {
                    violation()
                }
            }
        }
    }

    fn session_kind(&self) -> SessionKind {
        match self.purpose {
            ConnectionPurpose::Presence => SessionKind::Presence,
            ConnectionPurpose::TransferData => SessionKind::TransferStream,
            ConnectionPurpose::Control if self.guard.bound_transfer().is_some() => SessionKind::TransferStream,
            ConnectionPurpose::Control => SessionKind::WithoutTransfer,
        }
    }

    async fn handle_control_message(&mut self, body: &[u8]) -> Option<SessionEndReason> {
        match ControlMessage::receive(body) {
            Ok(ReceivedControlMessage::Valid(message)) => self.admit(message).await,
            Ok(ReceivedControlMessage::Malformed(malformed)) => self.handle_malformed_message(malformed).await,
            Ok(ReceivedControlMessage::UnsupportedType) => self.answer(ErrorCode::UnsupportedMessageType, None),
            Err(_) => Some(SessionEndReason::Failed(TransportFailure::ProtocolViolation)),
        }
    }

    async fn admit(&mut self, message: ControlMessage) -> Option<SessionEndReason> {
        match self.guard.admit(&message) {
            Admission::Deliver => self.deliver(SessionInbound::Message(message)).await,
            Admission::DeliverAndClose => Some(
                self.deliver(SessionInbound::Message(message))
                    .await
                    .unwrap_or(SessionEndReason::PairingFinished),
            ),
            Admission::ReplyAndClose(reply) => {
                Some(self.send_reply(&reply).unwrap_or(SessionEndReason::PairingFinished))
            }
            Admission::Answer(code) => self.answer(code, None),
            Admission::AnswerAndClose(code) => Some(SessionEndReason::RefusedLocally(code)),
            Admission::Displaced(displacement) => Some(RecordWithdrawal::reason_of_displacement(displacement)),
        }
    }

    async fn handle_malformed_message(&mut self, malformed: MalformedControlMessage) -> Option<SessionEndReason> {
        if malformed.is_error_message {
            let internal_error = malformed.into_internal_error();
            return self.admit(ControlMessage::Error(internal_error)).await;
        }
        match malformed.transfer_identifier {
            Some(identifier) if self.guard.bound_transfer().as_ref() == Some(&identifier) => {
                if let Some(reason) = self.answer(ErrorCode::MalformedMessage, Some(identifier.clone())) {
                    return Some(reason);
                }
                self.deliver(SessionInbound::MalformedTransferMessage(identifier)).await
            }
            _ => self.answer(ErrorCode::MalformedMessage, None),
        }
    }

    fn answer(&mut self, code: ErrorCode, transfer_identifier: Option<UuidIdentifier>) -> Option<SessionEndReason> {
        let error = wdt_protocol::Error::builder()
            .code(code)
            .maybe_transfer_identifier(transfer_identifier)
            .build();
        self.send_reply(&ControlMessage::Error(error))
    }

    fn send_reply(&mut self, reply: &ControlMessage) -> Option<SessionEndReason> {
        let record = RecordCodec::control_record(reply).ok()?;
        match self.writer.try_send(WriterCommand::Send(record)) {
            Ok(()) => None,
            Err(TrySendError::Full(_)) => Some(SessionEndReason::Failed(TransportFailure::WriteStall)),
            Err(TrySendError::Closed(_)) => self
                .writer_failure
                .borrow()
                .is_none()
                .then_some(SessionEndReason::ClosedLocally),
        }
    }

    async fn deliver(&mut self, item: SessionInbound) -> Option<SessionEndReason> {
        let permit = match self.inbound.try_reserve() {
            Ok(permit) => permit,
            Err(TrySendError::Closed(())) => return Some(SessionEndReason::ClosedLocally),
            Err(TrySendError::Full(())) => {
                let deadline = self.next_deadline();
                tokio::select! {
                    biased;
                    reason = self.withdrawal.occurred(&mut self.revocations) => return Some(reason),
                    reason = Self::reached(deadline) => return Some(self.withdrawal.reason().unwrap_or(reason)),
                    reason = Self::own_side_ended(self.guard.binding(), &mut self.writer_failure) => return Some(reason),
                    permit = self.inbound.reserve() => match permit {
                        Ok(permit) => permit,
                        Err(_) => return Some(SessionEndReason::ClosedLocally),
                    },
                }
            }
        };
        if let Some(reason) = self.reason_to_end_now() {
            return Some(reason);
        }
        permit.send(item);
        self.last_record_at = Instant::now();
        None
    }
}
