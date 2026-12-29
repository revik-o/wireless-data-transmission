use std::io::ErrorKind;
use std::time::Duration;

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

use crate::{
    AbortableSource, Admission, CloseMode, CloseSignal, ConnectionPurpose, FrameFailure, FrameReader, GracefulClose,
    RecordCodec, RecordWithdrawal, SessionActivity, SessionBinding, SessionEndReason, SessionGuard, SessionInbound,
    TransportFailure, TrustRevocation, WriterEnd,
};

const READING_AFTER_WRITER_FAILURE: Duration = Duration::from_secs(5);

#[derive(bon::Builder)]
pub(crate) struct SessionReader<Source> {
    frames: FrameReader<Source>,
    cipher: TransportCipher,
    guard: SessionGuard,
    purpose: ConnectionPurpose,
    inbound: mpsc::Sender<SessionInbound>,
    writer: mpsc::Sender<Record>,
    close: CloseSignal,
    activity: watch::Receiver<SessionActivity>,
    writer_end: watch::Receiver<Option<WriterEnd>>,
    revocations: broadcast::Receiver<TrustRevocation>,
    withdrawal: RecordWithdrawal,
    refusal: Option<ErrorCode>,
    #[builder(skip = Instant::now())]
    last_record_at: Instant,
    #[builder(skip)]
    writer_failure_end: Option<(Instant, SessionEndReason)>,
}

impl<Source: AbortableSource> SessionReader<Source> {
    pub(crate) async fn run(mut self, end: oneshot::Sender<SessionEndReason>) {
        let reason = self.read_until_end().await;
        let is_failed = matches!(reason, SessionEndReason::Failed(_));
        self.guard.binding().release_at_end();
        self.close.request(CloseMode::after(&reason));
        drop(self.inbound);
        let _ = end.send(reason);
        if self.close.is_of_a_stranger() {
            self.frames.source_mut().reset_when_closed();
        }
        if matches!(self.close.mode(), Some(CloseMode::Graceful(_) | CloseMode::Revocation)) {
            GracefulClose::drain_while_the_writer_closes(self.frames.source_mut(), &self.close, &mut self.writer_end)
                .await;
        }
        let is_writer_lost = self.writer_end.has_changed().is_err() && self.writer_end.borrow().is_none();
        if is_failed || is_writer_lost {
            self.frames.source_mut().reset_when_closed();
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
                failure = Self::writer_failed(&mut self.writer_end), if self.writer_failure_end.is_none() => {
                    if failure.is_none() {
                        return SessionEndReason::Failed(TransportFailure::Unexpected);
                    }
                }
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
            && let Some(WriterEnd::Reset(Some(failure))) = *self.writer_end.borrow()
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
        writer_end: &mut watch::Receiver<Option<WriterEnd>>,
    ) -> SessionEndReason {
        tokio::select! {
            biased;
            () = binding.pairing_finished() => SessionEndReason::PairingFinished,
            failure = Self::writer_failed(writer_end) => {
                SessionEndReason::Failed(failure.unwrap_or(TransportFailure::Unexpected))
            }
        }
    }

    async fn writer_failed(writer_end: &mut watch::Receiver<Option<WriterEnd>>) -> Option<TransportFailure> {
        let _ = writer_end
            .wait_for(|end| matches!(end, Some(WriterEnd::Reset(Some(_)))))
            .await;
        let end = *writer_end.borrow();
        match end {
            Some(WriterEnd::Reset(Some(failure))) => Some(failure),
            None => None,
            Some(_) => std::future::pending().await,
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
                let _ = self.writer.try_send(Record::Pong);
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
            Admission::Ignore => None,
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
        match self.writer.try_send(record) {
            Ok(()) => None,
            Err(TrySendError::Full(_)) => Some(SessionEndReason::Failed(TransportFailure::WriteStall)),
            Err(TrySendError::Closed(_)) => match *self.writer_end.borrow() {
                Some(WriterEnd::Reset(Some(_))) => None,
                _ if self.close.is_requested() => Some(SessionEndReason::ClosedLocally),
                _ => Some(SessionEndReason::Failed(TransportFailure::Unexpected)),
            },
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
                    reason = Self::own_side_ended(self.guard.binding(), &mut self.writer_end) => return Some(reason),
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

#[cfg(test)]
mod tests {
    use std::sync::Arc;

    use tokio::sync::{broadcast, mpsc, oneshot, watch};
    use tokio::time::timeout;
    use wdt_crypto::NoiseRole;
    use wdt_protocol::Record;

    use super::SessionReader;
    use crate::conformance_tests::scripted_peer::EVENT_LIMIT;
    use crate::observed_transport::observed_ends;
    use crate::test_support::{FakePairingAdmission, FakeTrustView, fingerprint_of_key_seed, finished_sessions};
    use crate::{
        CloseSignal, ConnectionIntent, ConnectionLimits, ConnectionPurpose, FrameWriter, PeerStanding, RecordCodec,
        RecordWithdrawal, SessionActivity, SessionBinding, SessionEndReason, SessionGuard, SessionScope,
        SessionStanding, TransportFailure,
    };

    #[tokio::test(start_paused = true)]
    async fn a_reply_to_a_writer_that_goes_down_unasked_fails_the_session_and_resets_the_connection() {
        let (frames, sink, mut peer_end, socket) = observed_ends(4_096);
        drop(sink);
        let standing = SessionStanding::builder()
            .trust_view(FakeTrustView::arc())
            .remote_fingerprint(fingerprint_of_key_seed(1))
            .admitted_standing(PeerStanding::Unknown)
            .identity_generation(0)
            .revocation_count(0)
            .build();
        let close = CloseSignal::builder().standing(standing.clone()).build();
        let withdrawal = RecordWithdrawal::builder()
            .standing(standing.clone())
            .close(close.clone())
            .build();
        let guard = SessionGuard::builder()
            .standing(standing)
            .local_role(NoiseRole::Responder)
            .connection_intent(ConnectionIntent::control())
            .scope(SessionScope::FullTrust)
            .connection_limits(Arc::new(ConnectionLimits::default()))
            .pairing_admission(Arc::new(FakePairingAdmission::default()))
            .binding(SessionBinding::new(None, None))
            .build();
        let ((mut peer_cipher, _), (_, receive_cipher)) = finished_sessions();
        let (writer, commands) = mpsc::channel(1);
        drop(commands);
        let (_writer_end, writer_end_receiver) = watch::channel(None);
        let (_activity, activity_receiver) = watch::channel(SessionActivity::Idle);
        let (_revocation_sender, revocations) = broadcast::channel(1);
        let (inbound, _inbound_receiver) = mpsc::channel(1);
        let (end, end_receiver) = oneshot::channel();
        let reader = SessionReader::builder()
            .frames(frames)
            .cipher(receive_cipher)
            .guard(guard)
            .purpose(ConnectionPurpose::Control)
            .inbound(inbound)
            .writer(writer)
            .close(close)
            .activity(activity_receiver)
            .writer_end(writer_end_receiver)
            .revocations(revocations)
            .withdrawal(withdrawal)
            .build();
        let message_of_unknown_type = Record::ControlMessage {
            body: br#"{"type":"futureMessage"}"#.to_vec(),
        };
        let frame = RecordCodec::seal(&mut peer_cipher, &message_of_unknown_type).unwrap();
        FrameWriter::write_frame(&mut peer_end.writer, &frame).await.unwrap();

        timeout(EVENT_LIMIT, reader.run(end))
            .await
            .expect("the reader did not end");

        assert_eq!(
            end_receiver.await,
            Ok(SessionEndReason::Failed(TransportFailure::Unexpected))
        );
        assert!(socket.is_reset());
    }
}
