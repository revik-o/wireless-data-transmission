use std::io::ErrorKind;

use tokio::io::AsyncRead;
use tokio::sync::broadcast::{self, error::RecvError};
use tokio::sync::mpsc::{self, error::TrySendError};
use tokio::sync::watch;
use tokio::time::{Instant, sleep_until, timeout};
use wdt_crypto::{DeviceFingerprint, TransportCipher};
use wdt_protocol::{
    ControlMessage, ErrorCode, ProtocolError, ProtocolLimits, ProtocolTimeouts, Record, SessionKind, UuidIdentifier,
};

use crate::session_writer::PriorityClose;
use crate::{
    Admission, AdmissionPermit, ConnectionPurpose, DisplacementSignal, FrameFailure, FrameReader, GracefulClose,
    RecordCodec, SessionActivity, SessionDisplacement, SessionEndReason, SessionGuard, SessionInbound,
    TransportFailure, TrustRevocation, WriterCommand,
};

#[derive(bon::Builder)]
pub(crate) struct SessionReader<Source> {
    frames: FrameReader<Source>,
    cipher: TransportCipher,
    guard: SessionGuard,
    remote_fingerprint: DeviceFingerprint,
    purpose: ConnectionPurpose,
    inbound: mpsc::Sender<SessionInbound>,
    writer: mpsc::Sender<WriterCommand>,
    priority_close: watch::Sender<Option<PriorityClose>>,
    activity: watch::Receiver<SessionActivity>,
    writer_failure: watch::Receiver<Option<TransportFailure>>,
    revocations: broadcast::Receiver<TrustRevocation>,
    refusal: Option<ErrorCode>,
    displacement: Option<DisplacementSignal>,
    admission_permit: Option<AdmissionPermit>,
    #[builder(skip = Instant::now())]
    last_record_at: Instant,
}

impl<Source: AsyncRead + Unpin + Send> SessionReader<Source> {
    pub(crate) async fn run(mut self) {
        let reason = self.read_until_end().await;
        self.guard.binding().release_registration();
        drop(self.admission_permit.take());
        self.close_writer(&reason);
        if !matches!(reason, SessionEndReason::Failed(_)) {
            GracefulClose::drain_until_peer_closes(self.frames.source_mut()).await;
        }
        let inbound = self.inbound.clone();
        drop(self);
        let _ = inbound.send(SessionInbound::Ended(reason)).await;
    }

    fn close_writer(&self, reason: &SessionEndReason) {
        let is_queued = match reason {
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
            let silence_deadline = self.last_record_at + self.activity.borrow().silence_timeout();
            let closing_deadline = self.guard.closing_deadline();
            let closing_instant = closing_deadline
                .as_ref()
                .map_or(silence_deadline, |(instant, _)| *instant);
            tokio::select! {
                biased;
                () = Self::trust_was_revoked(&mut self.revocations, &self.guard, &self.remote_fingerprint) => {
                    return SessionEndReason::RefusedLocally(ErrorCode::UntrustedPeer);
                }
                displacement = Self::displaced(&mut self.displacement) => return Self::reason_of_displacement(displacement),
                frame = self.frames.next_frame(&allowed_lengths) => match frame {
                    Ok(frame) => {
                        if let Some(reason) = self.handle_frame(&frame).await {
                            return reason;
                        }
                    }
                    Err(failure) => return Self::reason_of(failure),
                },
                () = sleep_until(silence_deadline) => return SessionEndReason::Failed(TransportFailure::SilenceTimeout),
                () = sleep_until(closing_instant), if closing_deadline.is_some() => {
                    return closing_deadline.map_or(SessionEndReason::ClosedLocally, |(_, reason)| reason);
                }
                () = self.guard.binding().pairing_finished() => return SessionEndReason::PairingFinished,
                changed = self.activity.changed() => {
                    if changed.is_err() {
                        return SessionEndReason::ClosedLocally;
                    }
                }
                Ok(()) = self.writer_failure.changed() => {
                    if let Some(failure) = *self.writer_failure.borrow() {
                        return SessionEndReason::Failed(failure);
                    }
                }
            }
        }
    }

    async fn displaced(displacement: &mut Option<DisplacementSignal>) -> SessionDisplacement {
        match displacement {
            Some(signal) => signal.displaced().await,
            None => std::future::pending().await,
        }
    }

    fn reason_of_displacement(displacement: SessionDisplacement) -> SessionEndReason {
        match displacement {
            SessionDisplacement::Superseded => SessionEndReason::Superseded,
            SessionDisplacement::DuplicateSession => SessionEndReason::RefusedLocally(ErrorCode::DuplicateSession),
        }
    }

    async fn trust_was_revoked(
        revocations: &mut broadcast::Receiver<TrustRevocation>,
        guard: &SessionGuard,
        remote_fingerprint: &DeviceFingerprint,
    ) {
        loop {
            match revocations.recv().await {
                Ok(revocation) if revocation.applies_to(remote_fingerprint) => return,
                Err(RecvError::Lagged(_)) if guard.has_lost_standing() => return,
                Ok(_) | Err(RecvError::Lagged(_)) => {}
                Err(RecvError::Closed) => std::future::pending::<()>().await,
            }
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
        if let Some(displacement) = self.displacement.as_mut().and_then(DisplacementSignal::try_displaced) {
            return Some(Self::reason_of_displacement(displacement));
        }
        if self.guard.has_lost_standing() {
            return Some(SessionEndReason::RefusedLocally(ErrorCode::UntrustedPeer));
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
        match ControlMessage::decode(body) {
            Ok(message) => match self.guard.admit(&message) {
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
                Admission::Displaced(displacement) => Some(Self::reason_of_displacement(displacement)),
            },
            Err(ProtocolError::UnsupportedMessageType) => self.answer(ErrorCode::UnsupportedMessageType, None),
            Err(ProtocolError::MalformedMessage) => self.handle_malformed_message(body).await,
            Err(_) => Some(SessionEndReason::Failed(TransportFailure::ProtocolViolation)),
        }
    }

    async fn handle_malformed_message(&mut self, body: &[u8]) -> Option<SessionEndReason> {
        let readable: Option<serde_json::Value> = serde_json::from_slice(body).ok();
        let member = |name: &str| readable.as_ref().and_then(|value| value.get(name)?.as_str());
        let transfer_identifier =
            member("transferIdentifier").and_then(|text| UuidIdentifier::new(text.to_owned()).ok());
        if member("type") == Some("error") {
            let internal_error = wdt_protocol::Error::builder()
                .code(ErrorCode::InternalError)
                .maybe_transfer_identifier(transfer_identifier)
                .build();
            return self
                .deliver(SessionInbound::Message(ControlMessage::Error(internal_error)))
                .await;
        }
        match transfer_identifier {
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
            Err(TrySendError::Closed(_)) => Some(SessionEndReason::ClosedLocally),
        }
    }

    async fn deliver(&mut self, item: SessionInbound) -> Option<SessionEndReason> {
        tokio::select! {
            sent = timeout(ProtocolTimeouts::WRITE_STALL, self.inbound.send(item)) => match sent {
                Ok(Ok(())) => None,
                Ok(Err(_)) => Some(SessionEndReason::ClosedLocally),
                Err(_) => Some(SessionEndReason::Failed(TransportFailure::WriteStall)),
            },
            () = Self::trust_was_revoked(&mut self.revocations, &self.guard, &self.remote_fingerprint) => {
                Some(SessionEndReason::RefusedLocally(ErrorCode::UntrustedPeer))
            }
        }
    }
}
