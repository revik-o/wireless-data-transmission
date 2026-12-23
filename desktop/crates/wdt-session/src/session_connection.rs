use std::sync::Arc;

use tokio::io::AsyncRead;
use tokio::sync::{mpsc, watch};
use tokio_stream::wrappers::ReceiverStream;
use wdt_crypto::{DeviceFingerprint, NoiseRole, SasCode};
use wdt_protocol::{ControlMessage, DeviceHello, Record};

use crate::session_writer::PriorityClose;
use crate::{
    AbortableSink, ConnectionIntent, ConnectionPurpose, DuplicateKey, EstablishedHandshake, FrameReader,
    PairingResultDirection, RecordCodec, SessionActivity, SessionBinding, SessionContext, SessionError, SessionGuard,
    SessionInbound, SessionPhase, SessionPhaseTracker, SessionReader, SessionStanding, SessionWriter, WriterCommand,
};

const QUEUE_CAPACITY: usize = 64;

pub struct SessionConnection {
    pub role: NoiseRole,
    pub remote_fingerprint: DeviceFingerprint,
    pub remote_device_hello: DeviceHello,
    pub connection_intent: ConnectionIntent,
    pub sas_code: SasCode,
    commands: mpsc::Sender<WriterCommand>,
    priority_close: watch::Sender<Option<PriorityClose>>,
    activity: watch::Sender<SessionActivity>,
    inbound: Option<mpsc::Receiver<SessionInbound>>,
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
            revocations,
        } = established;
        let (command_sender, command_receiver) = mpsc::channel(QUEUE_CAPACITY);
        let (inbound_sender, inbound_receiver) = mpsc::channel(QUEUE_CAPACITY);
        let (activity_sender, activity_receiver) = watch::channel(SessionActivity::Idle);
        let (priority_sender, priority_receiver) = watch::channel(None);
        let (failure_sender, failure_receiver) = watch::channel(None);
        let standing = SessionStanding::builder()
            .trust_view(context.trust_view().clone())
            .remote_fingerprint(remote_fingerprint)
            .admitted_standing(admitted_standing)
            .identity_generation(identity_generation)
            .build();
        let initiator = match role {
            NoiseRole::Initiator => local_fingerprint,
            NoiseRole::Responder => remote_fingerprint,
        };
        let establishment_key = DuplicateKey::at_establishment(&connection_intent);
        let (registration, displacement, refusal) =
            match context
                .session_registry()
                .register(remote_fingerprint, initiator, establishment_key.clone())
            {
                Ok((registration, displacement)) => (Some(registration), Some(displacement), None),
                Err(code) => (None, None, Some(code)),
            };
        let binding = SessionBinding::new(establishment_key, registration);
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
            .remote_fingerprint(remote_fingerprint)
            .purpose(connection_intent.connection_purpose)
            .inbound(inbound_sender)
            .writer(command_sender.clone())
            .priority_close(priority_sender.clone())
            .activity(activity_receiver.clone())
            .writer_failure(failure_receiver)
            .revocations(revocations)
            .maybe_refusal(refusal)
            .maybe_displacement(displacement)
            .maybe_admission_permit(admission_permit)
            .build();
        let writer = SessionWriter::builder()
            .sink(sink)
            .cipher(send_cipher)
            .commands(command_receiver)
            .priority_close(priority_receiver)
            .activity(activity_receiver)
            .failure(failure_sender)
            .standing(standing)
            .build();
        phase_tracker.advance_to(SessionPhase::Established);
        tokio::spawn(async move {
            reader.run().await;
            phase_tracker.advance_to(SessionPhase::Closed);
        });
        tokio::spawn(writer.run());
        Self {
            role,
            remote_fingerprint,
            remote_device_hello,
            connection_intent,
            sas_code,
            commands: command_sender,
            priority_close: priority_sender,
            activity: activity_sender,
            inbound: Some(inbound_receiver),
            binding,
            is_token_session,
        }
    }

    pub fn subscribe(&mut self) -> Option<ReceiverStream<SessionInbound>> {
        self.inbound.take().map(ReceiverStream::new)
    }

    pub async fn send_record(&self, record: Record) -> Result<(), SessionError> {
        self.commands
            .send(WriterCommand::Send(record))
            .await
            .map_err(|_| SessionError::SessionClosed)
    }

    pub async fn send_message(&self, message: &ControlMessage) -> Result<(), SessionError> {
        let record = RecordCodec::control_record(message)?;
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

    pub fn close(&self) {
        PriorityClose::Finish.request(&self.priority_close);
    }
}
