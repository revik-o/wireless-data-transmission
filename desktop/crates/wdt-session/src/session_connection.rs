use std::sync::Arc;

use tokio::io::AsyncRead;
use tokio::sync::{mpsc, oneshot, watch};
use wdt_crypto::{DeviceFingerprint, NoiseRole, SasCode};
use wdt_protocol::{ControlMessage, DeviceHello, ErrorCode, Record};

use crate::{
    AbortableSink, CloseMode, CloseSignal, ConnectionIntent, ConnectionPurpose, DisplacementSignal, DuplicateKey,
    EstablishedHandshake, FrameReader, PairingResultDirection, RecordCodec, RecordWithdrawal, SessionActivity,
    SessionBinding, SessionContext, SessionEndReason, SessionError, SessionGuard, SessionInbound, SessionInboundStream,
    SessionPhase, SessionPhaseTracker, SessionReader, SessionRegistration, SessionStanding, SessionWriter,
};

const QUEUE_CAPACITY: usize = 64;

pub struct SessionConnection {
    pub role: NoiseRole,
    pub remote_fingerprint: DeviceFingerprint,
    pub remote_device_hello: DeviceHello,
    pub connection_intent: ConnectionIntent,
    pub sas_code: SasCode,
    commands: mpsc::Sender<Record>,
    activity: watch::Sender<SessionActivity>,
    close: CloseSignal,
    standing: SessionStanding,
    inbound: Option<SessionInboundStream>,
    binding: SessionBinding,
    is_token_session: bool,
}

impl SessionConnection {
    pub(crate) fn start<Source, Sink>(
        established: EstablishedHandshake,
        frames: FrameReader<Source>,
        sink: Sink,
        context: &SessionContext,
        phase_tracker: Arc<SessionPhaseTracker>,
    ) -> Self
    where
        Source: AsyncRead + Unpin + Send + 'static,
        Sink: AbortableSink,
    {
        let EstablishedHandshake {
            role,
            local_fingerprint,
            remote_fingerprint,
            remote_device_hello,
            connection_intent,
            sas_code,
            send_cipher,
            receive_cipher,
            scope,
            admitted_standing,
            admission_permit,
            admitted_pairing_token,
            identity_generation,
            revocation_count,
            revocations,
        } = established;
        let (command_sender, command_receiver) = mpsc::channel(QUEUE_CAPACITY);
        let (inbound_sender, inbound_receiver) = mpsc::channel::<SessionInbound>(QUEUE_CAPACITY);
        let (end_sender, end_receiver) = oneshot::channel();
        let (activity_sender, activity_receiver) = watch::channel(SessionActivity::Idle);
        let (writer_end_sender, writer_end_receiver) = watch::channel(None);
        let standing = SessionStanding::builder()
            .trust_view(context.trust_view().clone())
            .remote_fingerprint(remote_fingerprint)
            .admitted_standing(admitted_standing)
            .identity_generation(identity_generation)
            .revocation_count(revocation_count)
            .build();
        let initiator = match role {
            NoiseRole::Initiator => local_fingerprint,
            NoiseRole::Responder => remote_fingerprint,
        };
        let establishment_key = DuplicateKey::at_establishment(&connection_intent);
        let (registration, displacement, refusal) =
            Self::register(context, remote_fingerprint, initiator, establishment_key.clone());
        let close = Self::close_signal(standing.clone(), displacement.clone(), refusal);
        let binding = SessionBinding::new(establishment_key, registration);
        let withdrawal = RecordWithdrawal::builder()
            .standing(standing.clone())
            .maybe_displacement(displacement)
            .close(close.clone())
            .build();
        let is_token_session = admitted_pairing_token.is_some();
        let guard = SessionGuard::builder()
            .standing(standing.clone())
            .local_role(role)
            .connection_intent(connection_intent.clone())
            .scope(scope)
            .connection_limits(context.connection_limits().clone())
            .maybe_admitted_pairing_token(admitted_pairing_token)
            .binding(binding.clone())
            .build();
        let reader = SessionReader::builder()
            .frames(frames)
            .cipher(receive_cipher)
            .guard(guard)
            .purpose(connection_intent.connection_purpose)
            .inbound(inbound_sender)
            .writer(command_sender.clone())
            .close(close.clone())
            .activity(activity_receiver.clone())
            .writer_end(writer_end_receiver)
            .revocations(revocations)
            .withdrawal(withdrawal.clone())
            .maybe_refusal(refusal)
            .maybe_admission_permit(admission_permit)
            .build();
        let writer = SessionWriter::builder()
            .sink(sink)
            .cipher(send_cipher)
            .commands(command_receiver)
            .close(close.clone())
            .binding(binding.clone())
            .activity(activity_receiver)
            .end(writer_end_sender)
            .standing(standing.clone())
            .build();
        let inbound = SessionInboundStream::builder()
            .records(inbound_receiver)
            .end(end_receiver)
            .withdrawal(withdrawal)
            .build();
        Self::spawn_tasks(reader, writer, end_sender, phase_tracker);
        Self {
            role,
            remote_fingerprint,
            remote_device_hello,
            connection_intent,
            sas_code,
            commands: command_sender,
            activity: activity_sender,
            close,
            standing,
            inbound: Some(inbound),
            binding,
            is_token_session,
        }
    }

    fn register(
        context: &SessionContext,
        remote_fingerprint: DeviceFingerprint,
        initiator: DeviceFingerprint,
        duplicate_key: Option<DuplicateKey>,
    ) -> (
        Option<SessionRegistration>,
        Option<DisplacementSignal>,
        Option<ErrorCode>,
    ) {
        match context
            .session_registry()
            .register(remote_fingerprint, initiator, duplicate_key)
        {
            Ok((registration, displacement)) => (Some(registration), Some(displacement), None),
            Err(code) => (None, None, Some(code)),
        }
    }

    fn close_signal(
        standing: SessionStanding,
        displacement: Option<DisplacementSignal>,
        refusal: Option<ErrorCode>,
    ) -> CloseSignal {
        let close = CloseSignal::builder()
            .standing(standing)
            .maybe_displacement(displacement)
            .build();
        if let Some(code) = refusal {
            close.request(CloseMode::after(&SessionEndReason::RefusedLocally(code)));
        }
        close
    }

    fn spawn_tasks<Source, Sink>(
        reader: SessionReader<Source>,
        writer: SessionWriter<Sink>,
        end: oneshot::Sender<SessionEndReason>,
        phase_tracker: Arc<SessionPhaseTracker>,
    ) where
        Source: AsyncRead + Unpin + Send + 'static,
        Sink: AbortableSink,
    {
        phase_tracker.advance_to(SessionPhase::Established);
        tokio::spawn(async move {
            reader.run(end).await;
            phase_tracker.advance_to(SessionPhase::Closed);
        });
        tokio::spawn(writer.run());
    }

    pub fn subscribe(&mut self) -> Option<SessionInboundStream> {
        self.inbound.take()
    }

    pub async fn send_record(&self, record: Record) -> Result<(), SessionError> {
        record.check_limits().map_err(|_| SessionError::EncodingFailed)?;
        let room = tokio::select! {
            biased;
            () = self.close.requested() => return Err(SessionError::SessionClosed),
            room = self.commands.reserve() => room.map_err(|_| SessionError::SessionClosed)?,
        };
        self.close
            .while_open(|| room.send(record))
            .ok_or(SessionError::SessionClosed)
    }

    pub async fn send_message(&self, message: &ControlMessage) -> Result<(), SessionError> {
        let record = RecordCodec::control_record(message)?;
        if self.close.is_requested() {
            return Err(SessionError::SessionClosed);
        }
        let binds_on_send = self.role == NoiseRole::Initiator
            && self.connection_intent.connection_purpose == ConnectionPurpose::Control;
        if binds_on_send {
            self.binding
                .bind_if_unbound(message)
                .map_err(|_| SessionError::SessionClosed)?;
        }
        self.send_record(record).await?;
        if let (true, ControlMessage::PairingResult(result)) = (self.is_token_session, message) {
            let is_exchanged = self.binding.record_pairing_result(PairingResultDirection::Sent);
            if is_exchanged || !result.trusted {
                self.binding.finish_pairing();
            }
        }
        Ok(())
    }

    pub fn set_activity(&self, activity: SessionActivity) {
        self.activity.send_replace(activity);
    }

    pub fn is_trust_removed(&self) -> bool {
        self.standing.is_lost()
    }

    pub fn close_gracefully(&self) {
        self.binding.release_registration();
        self.close.request_by_owner(CloseMode::Graceful(None));
    }

    pub fn abort(&self) {
        self.binding.release_registration();
        self.close.request_by_owner(CloseMode::Abort);
    }
}

impl Drop for SessionConnection {
    fn drop(&mut self) {
        self.binding.release_registration();
        self.close.request(CloseMode::Graceful(None));
    }
}
