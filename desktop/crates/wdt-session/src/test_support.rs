use std::collections::{HashMap, HashSet};
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex, PoisonError};

use serde_json::Value;
use tokio::sync::{broadcast, watch};
use tokio::time::Instant;
use wdt_crypto::{
    DeviceFingerprint, HandshakePrologue, NoiseHandshake, NoiseRole, NoiseSession, StaticKeyPair, TransportCipher,
};
use wdt_protocol::{ControlMessage, DeviceHello, PairingToken, PresenceVisibility, ProtocolTimeouts, UuidIdentifier};

use crate::{
    InterfaceSource, ListenerAddressSelection, LocalTrustView, NetworkInterface, PairingAdmission, PeerStanding,
    TrustRevocation,
};

pub const DEVICE_HELLO_JSON: &str = r#"{"type":"deviceHello","deviceName":"Vector Laptop","deviceKind":"laptop","platform":"linux","operatingSystemVersion":"Debian 13","applicationVersion":"2.0.0","protocolVersion":1,"capabilities":["transfer","clipboard","presence","callEvents"],"maximumParallelStreams":4}"#;

pub fn sample_device_hello() -> DeviceHello {
    match ControlMessage::decode(DEVICE_HELLO_JSON.as_bytes()) {
        Ok(ControlMessage::DeviceHello(device_hello)) => device_hello,
        other => panic!("unexpected {other:?}"),
    }
}

pub fn key_pair(seed: u8) -> StaticKeyPair {
    StaticKeyPair::from_private_key(&[seed; 32]).unwrap()
}

pub fn static_key_pair_from_hex(private_key_hex: &str) -> StaticKeyPair {
    StaticKeyPair::from_private_key(&hex_to_bytes(private_key_hex).try_into().unwrap()).unwrap()
}

pub fn fingerprint_of_key_seed(seed: u8) -> DeviceFingerprint {
    key_pair(seed).fingerprint()
}

pub fn finished_sessions() -> ((TransportCipher, TransportCipher), (TransportCipher, TransportCipher)) {
    let (initiator, responder) = finished_noise_sessions();
    (initiator.into_ciphers(), responder.into_ciphers())
}

pub fn finished_noise_sessions() -> (NoiseSession, NoiseSession) {
    let prologue = HandshakePrologue::compose(&[1; 8], &[2; 8]);
    let (initiator_keys, responder_keys) = (key_pair(1), key_pair(2));
    let build = |role, keys: &StaticKeyPair| {
        NoiseHandshake::builder()
            .role(role)
            .static_key_pair(keys)
            .prologue(&prologue)
            .build()
            .unwrap()
    };
    let mut initiator = build(NoiseRole::Initiator, &initiator_keys);
    let mut responder = build(NoiseRole::Responder, &responder_keys);
    let message_one = initiator.write_message(&[]).unwrap();
    responder.read_message(&message_one).unwrap();
    let message_two = responder.write_message(&[]).unwrap();
    initiator.read_message(&message_two).unwrap();
    let message_three = initiator.write_message(b"{\"connectionPurpose\":\"control\"}").unwrap();
    responder.read_message(&message_three).unwrap();
    (initiator.into_session().unwrap(), responder.into_session().unwrap())
}

struct TrustState {
    standings: HashMap<DeviceFingerprint, PeerStanding>,
    revocation_counts: HashMap<DeviceFingerprint, u64>,
    accepted_transfers: HashMap<DeviceFingerprint, Vec<UuidIdentifier>>,
    visibility: PresenceVisibility,
    is_pairing_screen_open: bool,
    valid_token: Option<(PairingToken, Instant)>,
    identity_generation: u64,
    static_key_pair: Arc<StaticKeyPair>,
}

pub struct FakeTrustView {
    state: Mutex<TrustState>,
    revocations: broadcast::Sender<TrustRevocation>,
    listening_allowed: watch::Sender<bool>,
    identity_generation_observer: Mutex<Option<Box<dyn Fn() + Send>>>,
}

impl Default for FakeTrustView {
    fn default() -> Self {
        Self {
            state: Mutex::new(TrustState {
                standings: HashMap::new(),
                revocation_counts: HashMap::new(),
                accepted_transfers: HashMap::new(),
                visibility: PresenceVisibility::TrustedOnly,
                is_pairing_screen_open: false,
                valid_token: None,
                identity_generation: 0,
                static_key_pair: Arc::new(key_pair(2)),
            }),
            revocations: broadcast::channel(8).0,
            listening_allowed: watch::channel(true).0,
            identity_generation_observer: Mutex::default(),
        }
    }
}

impl FakeTrustView {
    pub fn with_standing(fingerprint: DeviceFingerprint, standing: PeerStanding) -> Self {
        let view = Self::default();
        view.set_standing(fingerprint, standing);
        view
    }

    pub fn arc() -> Arc<Self> {
        Arc::new(Self::default())
    }

    fn state(&self) -> std::sync::MutexGuard<'_, TrustState> {
        self.state.lock().unwrap_or_else(PoisonError::into_inner)
    }

    pub fn standing_of_key_seed(&self, seed: u8) -> PeerStanding {
        self.standing_of(&fingerprint_of_key_seed(seed))
    }

    pub fn observe_identity_generation_reads(&self, observer: impl Fn() + Send + 'static) {
        let mut slot = self
            .identity_generation_observer
            .lock()
            .unwrap_or_else(PoisonError::into_inner);
        *slot = Some(Box::new(observer));
    }

    pub fn set_standing(&self, fingerprint: DeviceFingerprint, standing: PeerStanding) {
        self.state().standings.insert(fingerprint, standing);
    }

    pub fn remove_device(&self, fingerprint: DeviceFingerprint) {
        let mut state = self.state();
        state.standings.remove(&fingerprint);
        *state.revocation_counts.entry(fingerprint).or_default() += 1;
        state.accepted_transfers.remove(&fingerprint);
        drop(state);
        let _ = self.revocations.send(TrustRevocation::Device(fingerprint));
    }

    pub fn restore_standing(&self, fingerprint: DeviceFingerprint, standing: PeerStanding) {
        self.set_standing(fingerprint, standing);
        let _ = self.revocations.send(TrustRevocation::Device(fingerprint));
    }

    pub fn reset_identity(&self) {
        let mut state = self.state();
        state.standings.clear();
        state.accepted_transfers.clear();
        state.valid_token = None;
        state.identity_generation += 1;
        state.static_key_pair = Arc::new(StaticKeyPair::generate().unwrap());
        drop(state);
        let _ = self.revocations.send(TrustRevocation::IdentityReset);
    }

    pub fn accept_transfer_with_identifier(&self, fingerprint: DeviceFingerprint, identifier: UuidIdentifier) {
        self.state()
            .accepted_transfers
            .entry(fingerprint)
            .or_default()
            .push(identifier);
    }

    pub fn accept_transfer(&self, fingerprint: DeviceFingerprint) {
        let identifier = UuidIdentifier::new("6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b".to_owned()).unwrap();
        self.accept_transfer_with_identifier(fingerprint, identifier);
    }

    pub fn set_visibility(&self, visibility: PresenceVisibility) {
        self.state().visibility = visibility;
        self.publish_listening_allowed();
    }

    pub fn set_pairing_screen_open(&self, is_open: bool) {
        self.state().is_pairing_screen_open = is_open;
        self.publish_listening_allowed();
    }

    fn publish_listening_allowed(&self) {
        let state = self.state();
        let is_allowed = ListenerAddressSelection::is_open(state.visibility, state.is_pairing_screen_open);
        drop(state);
        self.listening_allowed.send_replace(is_allowed);
    }

    pub fn set_static_key_pair(&self, static_key_pair: StaticKeyPair) {
        self.state().static_key_pair = Arc::new(static_key_pair);
    }

    pub fn set_valid_token(&self, token: PairingToken) {
        self.state().valid_token = Some((token, Instant::now() + ProtocolTimeouts::PAIRING_TOKEN));
    }

    pub fn consume_token(&self) {
        self.state().valid_token = None;
    }

    pub fn is_token_still_valid(&self) -> bool {
        self.state().valid_token.is_some()
    }
}

impl LocalTrustView for FakeTrustView {
    fn standing_of(&self, fingerprint: &DeviceFingerprint) -> PeerStanding {
        self.state()
            .standings
            .get(fingerprint)
            .copied()
            .unwrap_or(PeerStanding::Unknown)
    }

    fn accepted_unfinished_transfers(&self, fingerprint: &DeviceFingerprint) -> Vec<UuidIdentifier> {
        self.state()
            .accepted_transfers
            .get(fingerprint)
            .cloned()
            .unwrap_or_default()
    }

    fn visibility(&self) -> PresenceVisibility {
        self.state().visibility
    }

    fn is_pairing_screen_open(&self) -> bool {
        self.state().is_pairing_screen_open
    }

    fn valid_pairing_token(&self) -> Option<PairingToken> {
        self.state()
            .valid_token
            .as_ref()
            .filter(|(_, expiry)| Instant::now() < *expiry)
            .map(|(shown, _)| shown.clone())
    }

    fn identity_generation(&self) -> u64 {
        let observer = self
            .identity_generation_observer
            .lock()
            .unwrap_or_else(PoisonError::into_inner);
        if let Some(observer) = observer.as_ref() {
            observer();
        }
        self.state().identity_generation
    }

    fn revocation_count(&self, fingerprint: &DeviceFingerprint) -> u64 {
        self.state()
            .revocation_counts
            .get(fingerprint)
            .copied()
            .unwrap_or_default()
    }

    fn static_key_pair(&self) -> Arc<StaticKeyPair> {
        Arc::clone(&self.state().static_key_pair)
    }

    fn subscribe_revocations(&self) -> broadcast::Receiver<TrustRevocation> {
        self.revocations.subscribe()
    }

    fn subscribe_listening_allowed(&self) -> watch::Receiver<bool> {
        self.listening_allowed.subscribe()
    }
}

#[derive(Default)]
pub struct FakePairingAdmission {
    expected_requesters: Mutex<HashSet<DeviceFingerprint>>,
    are_paused: AtomicBool,
}

impl FakePairingAdmission {
    fn expected_requesters(&self) -> std::sync::MutexGuard<'_, HashSet<DeviceFingerprint>> {
        self.expected_requesters.lock().unwrap_or_else(PoisonError::into_inner)
    }

    pub fn expect_crossing_request(&self, fingerprint: DeviceFingerprint) {
        self.expected_requesters().insert(fingerprint);
    }

    pub fn pause_strangers(&self) {
        self.are_paused.store(true, Ordering::SeqCst);
    }
}

impl PairingAdmission for FakePairingAdmission {
    fn claim_expected_crossing_request(&self, fingerprint: &DeviceFingerprint) -> bool {
        self.expected_requesters().remove(fingerprint)
    }

    fn are_strangers_paused(&self) -> bool {
        self.are_paused.load(Ordering::SeqCst)
    }
}

pub struct FakeInterfaceSource {
    interfaces: watch::Sender<Vec<NetworkInterface>>,
}

impl FakeInterfaceSource {
    pub fn loopback_only() -> Arc<Self> {
        Arc::new(Self {
            interfaces: watch::channel(vec![Self::loopback(true)]).0,
        })
    }

    pub fn loopback(is_up: bool) -> NetworkInterface {
        NetworkInterface::builder()
            .name("lo".to_owned())
            .address(std::net::Ipv4Addr::LOCALHOST)
            .prefix_length(8)
            .is_up(is_up)
            .build()
    }

    pub fn replace(&self, interfaces: Vec<NetworkInterface>) {
        self.interfaces.send_replace(interfaces);
    }
}

impl InterfaceSource for FakeInterfaceSource {
    fn subscribe(&self) -> watch::Receiver<Vec<NetworkInterface>> {
        self.interfaces.subscribe()
    }
}

pub fn read_vector_cases(relative_path: &str) -> Vec<Value> {
    let path = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../docs/protocol/vectors")
        .join(relative_path);
    let vector_file: Value = serde_json::from_str(&std::fs::read_to_string(path).unwrap()).unwrap();
    vector_file["cases"].as_array().unwrap().clone()
}

pub fn hex_to_bytes(hex: &str) -> Vec<u8> {
    (0..hex.len())
        .step_by(2)
        .map(|position| u8::from_str_radix(&hex[position..position + 2], 16).unwrap())
        .collect()
}
