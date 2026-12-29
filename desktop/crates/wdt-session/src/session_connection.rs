use std::sync::Arc;

use tokio::sync::{mpsc, oneshot, watch};
use wdt_crypto::{CryptoError, DeviceFingerprint, NoiseRole, SasExchangeSeed, SasExchangeStart};
use wdt_protocol::{ControlMessage, DeviceHello, ErrorCode, Record};

use crate::{
    AbortableSink, AbortableSource, CloseMode, CloseSignal, ClosingStranger, ConnectionIntent, ConnectionPurpose,
    DisplacementSignal, DuplicateKey, EstablishedHandshake, FrameReader, PairingResultDirection, RecordCodec,
    RecordWithdrawal, SessionActivity, SessionBinding, SessionContext, SessionEndReason, SessionError, SessionGuard,
    SessionInbound, SessionInboundStream, SessionPhaseTracker, SessionReader, SessionRegistration, SessionStanding,
    SessionSupervisor, SessionWriter,
};

const QUEUE_CAPACITY: usize = 64;
const INBOUND_QUEUE_CAPACITY_OF_A_STRANGER: usize = 16;

pub struct SessionConnection {
    pub role: NoiseRole,
    pub remote_fingerprint: DeviceFingerprint,
    pub remote_device_hello: DeviceHello,
    pub connection_intent: ConnectionIntent,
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
        mut sink: Sink,
        context: &SessionContext,
        phase_tracker: Arc<SessionPhaseTracker>,
    ) -> Self
    where
        Source: AbortableSource,
        Sink: AbortableSink,
    {
        let standing = Self::standing(context, &established);
        let establishment_key = DuplicateKey::at_establishment(&established.connection_intent);
        let (registration, displacement, refusal) = Self::register(context, &established, establishment_key.clone());
        let stranger = Self::stranger(context, &established);
        let inbound_capacity = Self::prepare_for(stranger.as_ref(), &mut sink);
        let close = Self::close_signal(standing.clone(), displacement.clone(), refusal, stranger);
        let EstablishedHandshake {
            role,
            remote_fingerprint,
            remote_device_hello,
            connection_intent,
            sas_exchange_seed,
            send_cipher,
            receive_cipher,
            scope,
            admission_permit,
            admitted_pairing_token,
            revocations,
            ..
        } = established;
        let (command_sender, command_receiver) = mpsc::channel(QUEUE_CAPACITY);
        let (inbound_sender, inbound_receiver) = mpsc::channel::<SessionInbound>(inbound_capacity);
        let (end_sender, end_receiver) = oneshot::channel();
        let (activity_sender, activity_receiver) = watch::channel(SessionActivity::Idle);
        let (writer_end_sender, writer_end_receiver) = watch::channel(None);
        let is_token_session = admitted_pairing_token.is_some();
        let binding = SessionBinding::new(establishment_key, registration);
        if connection_intent.connection_purpose == ConnectionPurpose::Control && !is_token_session {
            binding.hold_exchange_seed(sas_exchange_seed);
        }
        let withdrawal = RecordWithdrawal::builder()
            .standing(standing.clone())
            .maybe_displacement(displacement)
            .close(close.clone())
            .build();
        let guard = SessionGuard::builder()
            .standing(standing.clone())
            .local_role(role)
            .connection_intent(connection_intent.clone())
            .scope(scope)
            .connection_limits(context.connection_limits().clone())
            .pairing_admission(context.pairing_admission().clone())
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
            .close(close.clone())
            .binding(binding.clone())
            .maybe_admission_permit(admission_permit)
            .build();
        SessionSupervisor::builder()
            .reader(reader)
            .writer(writer)
            .end(end_sender)
            .close(close.clone())
            .binding(binding.clone())
            .phase_tracker(phase_tracker)
            .build()
            .start();
        Self {
            role,
            remote_fingerprint,
            remote_device_hello,
            connection_intent,
            commands: command_sender,
            activity: activity_sender,
            close,
            standing,
            inbound: Some(inbound),
            binding,
            is_token_session,
        }
    }

    fn standing(context: &SessionContext, established: &EstablishedHandshake) -> SessionStanding {
        SessionStanding::builder()
            .trust_view(context.trust_view().clone())
            .remote_fingerprint(established.remote_fingerprint)
            .admitted_standing(established.admitted_standing)
            .identity_generation(established.identity_generation)
            .revocation_count(established.revocation_count)
            .build()
    }

    fn register(
        context: &SessionContext,
        established: &EstablishedHandshake,
        duplicate_key: Option<DuplicateKey>,
    ) -> (
        Option<SessionRegistration>,
        Option<DisplacementSignal>,
        Option<ErrorCode>,
    ) {
        let initiator = match established.role {
            NoiseRole::Initiator => established.local_fingerprint,
            NoiseRole::Responder => established.remote_fingerprint,
        };
        match context
            .session_registry()
            .register(established.remote_fingerprint, initiator, duplicate_key)
        {
            Ok((registration, displacement)) => (Some(registration), Some(displacement), None),
            Err(code) => (None, None, Some(code)),
        }
    }

    fn stranger(context: &SessionContext, established: &EstablishedHandshake) -> Option<ClosingStranger> {
        (established.role == NoiseRole::Responder && established.scope.is_unknown_device()).then(|| {
            ClosingStranger::builder()
                .limits(Arc::clone(context.connection_limits()))
                .build()
        })
    }

    fn prepare_for<Sink: AbortableSink>(stranger: Option<&ClosingStranger>, sink: &mut Sink) -> usize {
        if stranger.is_none() {
            return QUEUE_CAPACITY;
        }
        sink.prepare_for_a_stranger();
        INBOUND_QUEUE_CAPACITY_OF_A_STRANGER
    }

    fn close_signal(
        standing: SessionStanding,
        displacement: Option<DisplacementSignal>,
        refusal: Option<ErrorCode>,
        stranger: Option<ClosingStranger>,
    ) -> CloseSignal {
        let close = CloseSignal::builder()
            .standing(standing)
            .maybe_displacement(displacement)
            .maybe_stranger(stranger)
            .build();
        if let Some(code) = refusal {
            close.request(CloseMode::after(&SessionEndReason::RefusedLocally(code)));
        }
        close
    }

    pub fn start_sas_exchange(&self) -> Result<SasExchangeStart, SessionError> {
        self.start_sas_exchange_with(SasExchangeSeed::start)
    }

    pub(crate) fn start_sas_exchange_with(
        &self,
        start: impl FnOnce(SasExchangeSeed) -> Result<SasExchangeStart, CryptoError>,
    ) -> Result<SasExchangeStart, SessionError> {
        if self.standing.is_lost() {
            return Err(SessionError::SessionClosed);
        }
        let seed = self
            .close
            .while_open(|| self.binding.take_exchange_seed())
            .ok_or(SessionError::SessionClosed)?
            .ok_or(SessionError::NoCodeExchange)?;
        start(seed).map_err(|error| {
            self.close_gracefully();
            SessionError::from(error)
        })
    }

    pub fn subscribe(&mut self) -> Option<SessionInboundStream> {
        self.inbound.take()
    }

    pub async fn send_record(&self, record: Record) -> Result<(), SessionError> {
        let message = match &record {
            Record::ControlMessage { body } => ControlMessage::decode(body).ok(),
            _ => None,
        };
        self.send(record, message.as_ref()).await
    }

    pub async fn send_message(&self, message: &ControlMessage) -> Result<(), SessionError> {
        let record = RecordCodec::control_record(message)?;
        self.send(record, Some(message)).await
    }

    async fn send(&self, record: Record, message: Option<&ControlMessage>) -> Result<(), SessionError> {
        record.check_limits().map_err(|_| SessionError::EncodingFailed)?;
        if self.close.is_requested() {
            return Err(SessionError::SessionClosed);
        }
        let binds_on_send = self.role == NoiseRole::Initiator
            && self.connection_intent.connection_purpose == ConnectionPurpose::Control;
        if let Some(message) = message.filter(|_| binds_on_send) {
            self.binding
                .bind_if_unbound(message)
                .map_err(|_| SessionError::SessionClosed)?;
        }
        let room = tokio::select! {
            biased;
            () = self.close.requested() => return Err(SessionError::SessionClosed),
            room = self.commands.reserve() => room.map_err(|_| SessionError::SessionClosed)?,
        };
        self.close
            .while_open(|| {
                if let Some(message) = message {
                    self.binding.note_message(message);
                    self.binding.advance_code_exchange(message);
                }
                room.send(record);
            })
            .ok_or(SessionError::SessionClosed)?;
        if let (true, Some(ControlMessage::PairingResult(result))) = (self.is_token_session, message) {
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
        self.binding.release_at_end();
        self.close.request_by_owner(CloseMode::Graceful(None));
    }

    pub fn abort(&self) {
        self.binding.release_at_end();
        self.close.request_by_owner(CloseMode::Abort);
    }
}

impl Drop for SessionConnection {
    fn drop(&mut self) {
        self.binding.release_at_end();
        self.close.request(CloseMode::Graceful(None));
    }
}
