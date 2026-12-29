use std::ops::RangeInclusive;
use std::sync::Arc;
use std::time::Duration;

use tokio::io::{AsyncReadExt, AsyncWriteExt, DuplexStream, ReadHalf, WriteHalf, duplex};
use tokio::task::JoinHandle;
use tokio::time::{Instant, sleep, sleep_until, timeout};
use wdt_crypto::{HandshakePrologue, NoiseHandshake, NoiseRole, SasExchangeSeed, StaticKeyPair, TransportCipher};
use wdt_protocol::Record;

use crate::test_support::{DEVICE_HELLO_JSON, FakePairingAdmission, FakeTrustView, key_pair, sample_device_hello};
use crate::{
    AbortableSink, AbortableSource, ConnectionIntent, ConnectionLimits, EstablishedHandshake, ExpectedPeer,
    FrameReader, HandshakeTimeouts, InitiatorHandshake, LocalTrustView, Preamble, RecordCodec, ResponderHandshake,
    SessionConnection, SessionContext, SessionError, SessionRegistry, TrustObservation,
};

pub const RESPONDER_ANSWER: [u8; 8] = *b"WDT2\x01\0\0\0";
pub const EVENT_LIMIT: Duration = Duration::from_secs(1_000);

pub struct DuplexEnd {
    pub reader: FrameReader<ReadHalf<DuplexStream>>,
    pub writer: WriteHalf<DuplexStream>,
}

impl DuplexEnd {
    pub fn pair() -> (Self, Self) {
        Self::pair_with_capacity(1 << 20)
    }

    pub fn pair_with_capacity(capacity: usize) -> (Self, Self) {
        let (first, second) = duplex(capacity);
        (Self::of(first), Self::of(second))
    }

    pub fn of(stream: DuplexStream) -> Self {
        let (reader, writer) = tokio::io::split(stream);
        Self {
            reader: FrameReader::new(reader),
            writer,
        }
    }

    pub async fn write_bytes(&mut self, bytes: &[u8]) {
        timeout(EVENT_LIMIT, self.writer.write_all(bytes))
            .await
            .expect("the bytes were not taken")
            .unwrap();
    }

    pub async fn read_preamble(&mut self) -> [u8; 8] {
        let mut preamble = [0_u8; 8];
        timeout(EVENT_LIMIT, self.reader.source_mut().read_exact(&mut preamble))
            .await
            .expect("no preamble arrived")
            .unwrap();
        preamble
    }

    pub async fn read_frame(&mut self, lengths: RangeInclusive<usize>) -> Vec<u8> {
        timeout(EVENT_LIMIT, self.reader.next_frame(&lengths))
            .await
            .expect("no frame arrived")
            .unwrap()
    }

    pub async fn deliver_trickled(&mut self, bytes: &[u8], start: Instant, first_byte_at: u64, interval: u64) {
        sleep_until(start + Duration::from_millis(first_byte_at)).await;
        if interval == 0 {
            return self.write_bytes(bytes).await;
        }
        for (position, byte) in bytes.iter().enumerate() {
            if position > 0 {
                sleep(Duration::from_millis(interval)).await;
            }
            self.write_bytes(&[*byte]).await;
        }
    }
}

pub fn framed(payload: &[u8]) -> Vec<u8> {
    [&u16::try_from(payload.len()).unwrap().to_be_bytes()[..], payload].concat()
}

pub struct ScriptedPeer {
    pub end: DuplexEnd,
    noise: Option<NoiseHandshake>,
    ciphers: Option<(TransportCipher, TransportCipher)>,
    sas_exchange_seed: Option<SasExchangeSeed>,
}

impl ScriptedPeer {
    pub fn new(end: DuplexEnd, keys: &StaticKeyPair, role: NoiseRole) -> Self {
        let prologue = HandshakePrologue::compose(&Preamble::initiator_bytes(), &RESPONDER_ANSWER);
        let noise = NoiseHandshake::builder()
            .role(role)
            .static_key_pair(keys)
            .prologue(&prologue)
            .build()
            .unwrap();
        Self {
            end,
            noise: Some(noise),
            ciphers: None,
            sas_exchange_seed: None,
        }
    }

    pub fn handshake_frame(&mut self, payload: &[u8]) -> Vec<u8> {
        framed(&self.noise.as_mut().unwrap().write_message(payload).unwrap())
    }

    pub fn handshake_message(&mut self, payload: &[u8]) -> Vec<u8> {
        self.noise.as_mut().unwrap().write_message(payload).unwrap()
    }

    pub async fn read_handshake_message(&mut self, lengths: RangeInclusive<usize>) -> Vec<u8> {
        let frame = self.end.read_frame(lengths).await;
        self.noise.as_mut().unwrap().read_message(&frame).unwrap()
    }

    pub fn finish_handshake(&mut self) {
        let session = self.noise.take().unwrap().into_session().unwrap();
        self.sas_exchange_seed = Some(session.sas_exchange_seed());
        self.ciphers = Some(session.into_ciphers());
    }

    pub fn take_sas_exchange_seed(&mut self) -> SasExchangeSeed {
        self.sas_exchange_seed.take().unwrap()
    }

    pub fn device_hello_frame(&mut self, device_hello_json: &str) -> Vec<u8> {
        let record = Record::ControlMessage {
            body: device_hello_json.as_bytes().to_vec(),
        };
        framed(&RecordCodec::seal(&mut self.ciphers.as_mut().unwrap().0, &record).unwrap())
    }

    pub fn seal_frame(&mut self, record: &Record) -> Vec<u8> {
        framed(&RecordCodec::seal(&mut self.ciphers.as_mut().unwrap().0, record).unwrap())
    }

    pub async fn read_record(&mut self) -> Record {
        let frame = self.end.read_frame(17..=65_535).await;
        RecordCodec::open(&mut self.ciphers.as_mut().unwrap().1, &frame).unwrap()
    }

    pub async fn read_record_until_closed(&mut self) -> Option<Record> {
        let frame = timeout(EVENT_LIMIT, self.end.reader.next_frame(&(17..=65_535)))
            .await
            .expect("neither a frame nor the end arrived")
            .ok()?;
        RecordCodec::open(&mut self.ciphers.as_mut().unwrap().1, &frame).ok()
    }

    pub async fn read_buffered_record(&mut self) -> Option<Record> {
        timeout(Duration::ZERO, self.read_record_until_closed())
            .await
            .ok()
            .flatten()
    }

    pub async fn play_initiator(&mut self, script: &InitiatorScript<'_>) {
        self.play_until_message_three().await;
        self.play_from_message_three(script).await;
    }

    pub async fn play_until_message_three(&mut self) {
        self.end.write_bytes(&Preamble::initiator_bytes()).await;
        let message_one = self.handshake_frame(&[]);
        self.end.write_bytes(&message_one).await;
        self.end.read_preamble().await;
        self.read_handshake_message(96..=96).await;
    }

    pub async fn play_responder(&mut self) {
        self.play_responder_with(DEVICE_HELLO_JSON).await;
    }

    pub async fn play_responder_until_message_two(&mut self) {
        self.end.read_preamble().await;
        self.end.write_bytes(&RESPONDER_ANSWER).await;
        self.read_handshake_message(32..=32).await;
        let message_two = self.handshake_frame(&[]);
        self.end.write_bytes(&message_two).await;
    }

    pub async fn play_responder_with(&mut self, first_record_json: &str) {
        self.play_responder_until_message_two().await;
        self.read_handshake_message(65..=320).await;
        self.finish_handshake();
        let device_hello = self.device_hello_frame(first_record_json);
        self.end.write_bytes(&device_hello).await;
    }

    pub async fn play_from_message_three(&mut self, script: &InitiatorScript<'_>) {
        let mut message_three = self.handshake_message(script.intent_payload);
        if script.flips_message_three {
            let last = message_three.len() - 1;
            message_three[last] ^= 1;
        }
        self.end.write_bytes(&framed(&message_three)).await;
        self.finish_handshake();
        let device_hello = self.device_hello_frame(script.device_hello_json);
        self.end.write_bytes(&device_hello).await;
    }
}

#[derive(bon::Builder)]
pub struct InitiatorScript<'script> {
    intent_payload: &'script [u8],
    #[builder(default = DEVICE_HELLO_JSON)]
    device_hello_json: &'script str,
    #[builder(default = false)]
    flips_message_three: bool,
}

pub struct ScriptedResponderRun {
    pub outcome: Result<EstablishedHandshake, SessionError>,
    pub device: DuplexEnd,
    pub script: ScriptedPeer,
}

pub struct Fixtures {
    pub trust_view: Arc<FakeTrustView>,
    pub connection_limits: Arc<ConnectionLimits>,
    pub session_registry: Arc<SessionRegistry>,
    pub pairing_admission: Arc<FakePairingAdmission>,
    pub handshake_timeouts: HandshakeTimeouts,
}

impl Fixtures {
    pub fn everyone_visible() -> Self {
        let trust_view = FakeTrustView::arc();
        trust_view.set_visibility(wdt_protocol::PresenceVisibility::Everyone);
        Self::with_view(trust_view)
    }

    pub fn with_view(trust_view: Arc<FakeTrustView>) -> Self {
        Self {
            trust_view,
            connection_limits: Arc::default(),
            session_registry: Arc::default(),
            pairing_admission: Arc::default(),
            handshake_timeouts: HandshakeTimeouts::default(),
        }
    }

    pub fn context(&self) -> SessionContext {
        self.context_with(self.handshake_timeouts)
    }

    pub fn tcp_context(&self) -> SessionContext {
        self.context_with(HandshakeTimeouts::for_a_loaded_machine())
    }

    fn context_with(&self, handshake_timeouts: HandshakeTimeouts) -> SessionContext {
        let trust_view: Arc<dyn LocalTrustView> = self.trust_view.clone();
        SessionContext::builder()
            .trust_view(trust_view)
            .pairing_admission(self.pairing_admission.clone())
            .handshake_timeouts(handshake_timeouts)
            .connection_limits(Arc::clone(&self.connection_limits))
            .session_registry(Arc::clone(&self.session_registry))
            .build()
    }

    pub fn start_connection(&self, established: EstablishedHandshake, device: DuplexEnd) -> SessionConnection {
        self.start_connection_over(established, device.reader, device.writer)
    }

    pub fn start_connection_over<Source: AbortableSource, Sink: AbortableSink>(
        &self,
        established: EstablishedHandshake,
        frames: FrameReader<Source>,
        sink: Sink,
    ) -> SessionConnection {
        let context = self.context();
        let phase_tracker = Arc::new(context.new_phase_tracker());
        SessionConnection::start(established, frames, sink, &context, phase_tracker)
    }

    pub fn spawn_responder(
        &self,
        mut device: DuplexEnd,
    ) -> JoinHandle<(Result<EstablishedHandshake, SessionError>, DuplexEnd)> {
        let trust_view: Arc<dyn LocalTrustView> = self.trust_view.clone();
        let connection_limits = Arc::clone(&self.connection_limits);
        tokio::spawn(async move {
            let outcome = ResponderHandshake::builder()
                .local_device_hello(sample_device_hello())
                .trust_view(trust_view)
                .connection_limits(connection_limits)
                .build()
                .run(&mut device.reader, &mut device.writer)
                .await;
            (outcome, device)
        })
    }

    pub async fn run_responder(&self, end: &mut DuplexEnd) -> Result<EstablishedHandshake, SessionError> {
        self.run_responder_with(end, None, None).await
    }

    pub async fn run_responder_with(
        &self,
        end: &mut DuplexEnd,
        static_key_pair: Option<StaticKeyPair>,
        ephemeral_private_key: Option<Vec<u8>>,
    ) -> Result<EstablishedHandshake, SessionError> {
        let trust_view: Arc<dyn LocalTrustView> = self.trust_view.clone();
        ResponderHandshake::builder()
            .maybe_static_key_pair(static_key_pair.map(Arc::new))
            .local_device_hello(sample_device_hello())
            .trust_view(trust_view)
            .connection_limits(Arc::clone(&self.connection_limits))
            .handshake_timeouts(self.handshake_timeouts)
            .maybe_ephemeral_private_key(ephemeral_private_key)
            .build()
            .run(&mut end.reader, &mut end.writer)
            .await
    }

    pub async fn run_initiator(
        &self,
        end: &mut DuplexEnd,
        expected_peer: ExpectedPeer,
        intent: ConnectionIntent,
    ) -> Result<EstablishedHandshake, SessionError> {
        self.run_initiator_with(end, Some(key_pair(1)), None, expected_peer, intent)
            .await
    }

    pub async fn run_initiator_with(
        &self,
        end: &mut DuplexEnd,
        static_key_pair: Option<StaticKeyPair>,
        ephemeral_private_key: Option<Vec<u8>>,
        expected_peer: ExpectedPeer,
        intent: ConnectionIntent,
    ) -> Result<EstablishedHandshake, SessionError> {
        self.initiator(static_key_pair, ephemeral_private_key, expected_peer, intent)
            .run(&mut end.reader, &mut end.writer)
            .await
    }

    pub fn initiator(
        &self,
        static_key_pair: Option<StaticKeyPair>,
        ephemeral_private_key: Option<Vec<u8>>,
        expected_peer: ExpectedPeer,
        intent: ConnectionIntent,
    ) -> InitiatorHandshake {
        let trust_view: Arc<dyn LocalTrustView> = self.trust_view.clone();
        let trust_observation = TrustObservation::starting_now(&*trust_view, expected_peer);
        InitiatorHandshake::builder()
            .maybe_static_key_pair(static_key_pair.map(Arc::new))
            .expected_peer(expected_peer)
            .connection_intent(intent)
            .local_device_hello(sample_device_hello())
            .trust_view(trust_view)
            .trust_observation(trust_observation)
            .handshake_timeouts(self.handshake_timeouts)
            .maybe_ephemeral_private_key(ephemeral_private_key)
            .build()
    }

    pub async fn run_responder_against_script(
        &self,
        peer_keys: &StaticKeyPair,
        script: &InitiatorScript<'_>,
    ) -> ScriptedResponderRun {
        self.run_responder_against_script_over(DuplexEnd::pair(), peer_keys, script)
            .await
    }

    pub async fn run_responder_against_script_over(
        &self,
        ends: (DuplexEnd, DuplexEnd),
        peer_keys: &StaticKeyPair,
        script: &InitiatorScript<'_>,
    ) -> ScriptedResponderRun {
        let (mut device, peer) = ends;
        let mut peer = ScriptedPeer::new(peer, peer_keys, NoiseRole::Initiator);
        let (outcome, ()) = tokio::join!(self.run_responder(&mut device), peer.play_initiator(script));
        let _first_record = peer.read_buffered_record().await;
        ScriptedResponderRun {
            outcome,
            device,
            script: peer,
        }
    }
}

pub fn failure_name(outcome: &Result<EstablishedHandshake, SessionError>) -> String {
    match outcome {
        Ok(_) => "valid".to_owned(),
        Err(SessionError::Handshake(kind)) => kind.wire_name().to_owned(),
        Err(SessionError::VersionUnsupported) => "versionUnsupported".to_owned(),
        Err(SessionError::PeerBusy) => "busy".to_owned(),
        Err(SessionError::ProtocolViolation) => "protocolViolation".to_owned(),
        Err(other) => format!("{other}"),
    }
}
