use std::collections::HashMap;
use std::time::Duration;

use serde_json::Value;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::sync::watch;
use tokio::task::JoinHandle;
use tokio::time::{advance, sleep, timeout};
use wdt_crypto::{NoiseRole, SasCode, StaticKeyPair};
use wdt_protocol::{ControlMessage, PairingToken, PresenceVisibility, Record, SasNonce, SasValue, UuidIdentifier};

use super::fake_pairing_application::FakePairingApplication;
use super::harness_code_exchange::HarnessCodeExchange;
use super::scripted_peer::{DuplexEnd, Fixtures, InitiatorScript, ScriptedPeer};
use crate::test_support::{hex_to_bytes, read_vector_cases, static_key_pair_from_hex};
use crate::{
    ConnectionIntent, ConnectionPurpose, EstablishedHandshake, ExpectedPeer, LocalTrustView, PeerStanding,
    SessionError, SessionInbound, StreamIndex,
};

const DECIDED_EXPECTATIONS: [&str; 8] = [
    "handshakeAborted",
    "error",
    "sessionClosed",
    "pong",
    "noMessage",
    "message",
    "localState",
    "sasMessage",
];
const DECIDED_LOCAL_STATES: [&str; 4] = ["unknownSessions", "trust", "shownCode", "connectionFailure"];
const DECIDED_LOCAL_ACTIONS: [&str; 5] = [
    "startPairing",
    "setVisibility",
    "removeTrustedDevice",
    "advanceTestClock",
    "resetIdentity",
];
const EXPECTED_TRUST_SCENARIO_COUNT: usize = 45;
const EXPECTED_PAIRING_SCENARIO_COUNT: usize = 21;
const EXPECTED_OWN_KEY_SCENARIO_COUNT: usize = 6;
const NEW_PAIRING_FILES: [(&str, &[usize], usize); 4] = [
    ("scenarios/pairing-exchange.json", &[9, 16, 17, 18, 19, 26], 22),
    (
        "scenarios/pairing-order.json",
        &[0, 2, 3, 4, 5, 6, 7, 8, 9, 15, 16, 18, 19, 20, 21, 22, 23],
        7,
    ),
    (
        "scenarios/pairing-place.json",
        &[0, 1, 10, 11, 28, 29, 31, 38, 39, 40, 44],
        34,
    ),
    ("scenarios/pairing-crossing.json", &[], 16),
];
const CASES_DECIDED_BY_THE_PAIRING_ENGINE: [&str; 4] = [
    "The timer fires at 120,000 ms, after the local result was sent",
    "A pairingResult false after the local side stored trust",
    "A pairingResult false after trust was stored",
    "The same for a device that was trusted by pairing before",
];

type LinkKey = (String, String);
type ResponderRun = JoinHandle<(Result<EstablishedHandshake, SessionError>, DuplexEnd)>;

fn expectation_kind(expectation: &Value) -> Option<String> {
    expectation
        .as_object()?
        .keys()
        .find(|member| !["peer", "session", "withinMilliseconds"].contains(&member.as_str()))
        .cloned()
}

fn is_decided_by_the_session(case: &Value) -> bool {
    case["steps"].as_array().unwrap().iter().all(|step| {
        if let Some(local) = step.get("local") {
            return DECIDED_LOCAL_ACTIONS.contains(&local["action"].as_str().unwrap());
        }
        let Some(expectation) = step.get("expect") else {
            return true;
        };
        let local_states_are_decided = expectation.get("localState").is_none_or(|local_state| {
            local_state
                .as_object()
                .unwrap()
                .keys()
                .all(|key| DECIDED_LOCAL_STATES.contains(&key.as_str()))
        });
        expectation_kind(expectation).is_some_and(|kind| DECIDED_EXPECTATIONS.contains(&kind.as_str()))
            && local_states_are_decided
    })
}

fn needs_the_pairing_engine(case: &Value) -> bool {
    let name = case["name"].as_str().unwrap();
    let needs_sas = case["steps"].as_array().unwrap().iter().any(|step| {
        let sent = step["peer"]["json"].as_str().unwrap_or_default();
        sent.contains("pairingConfirmation") || (sent.contains("pairingRequest") && !sent.contains("pairingToken"))
    });
    needs_sas
        || CASES_DECIDED_BY_THE_PAIRING_ENGINE
            .iter()
            .any(|prefix| name.starts_with(prefix))
}

fn starts_pairing_itself(case: &Value) -> bool {
    let steps = case["steps"].as_array().unwrap();
    steps.iter().any(|step| step["local"]["action"] == "startPairing")
}

fn peers_of(setup: &Value) -> HashMap<String, StaticKeyPair> {
    setup["peers"]
        .as_array()
        .unwrap()
        .iter()
        .map(|peer| {
            let keys = static_key_pair_from_hex(peer["staticPrivateKeyHex"].as_str().unwrap());
            assert_eq!(
                keys.fingerprint().to_lowercase_hex(),
                peer["deviceFingerprint"].as_str().unwrap()
            );
            (peer["name"].as_str().unwrap().to_owned(), keys)
        })
        .collect()
}

fn identifier_of(text: &str) -> UuidIdentifier {
    UuidIdentifier::new(text.to_owned()).unwrap()
}

fn standing_of(source: &str) -> PeerStanding {
    match source {
        "pairing" => PeerStanding::TrustedByPairing,
        "incomingOffer" => PeerStanding::TrustedFromOffer,
        _ => PeerStanding::Unknown,
    }
}

fn fixtures_of(setup: &Value, peers: &HashMap<String, StaticKeyPair>) -> Fixtures {
    let fixtures = Fixtures::everyone_visible();
    let view = &fixtures.trust_view;
    view.set_visibility(serde_json::from_value::<PresenceVisibility>(setup["visibility"].clone()).unwrap());
    view.set_pairing_screen_open(setup["pairingScreenOpen"].as_bool().unwrap());
    for entry in setup["trustStore"].as_array().unwrap() {
        let standing = standing_of(entry["source"].as_str().unwrap());
        view.set_standing(peers[entry["peer"].as_str().unwrap()].fingerprint(), standing);
    }
    for transfer in setup["transfers"].as_array().map_or(&[][..], Vec::as_slice) {
        if transfer["status"] == "unfinished" {
            view.accept_transfer_with_identifier(
                peers[transfer["peer"].as_str().unwrap()].fingerprint(),
                identifier_of(transfer["transferIdentifier"].as_str().unwrap()),
            );
        }
    }
    if let Some(private_key) = setup["identity"]["staticPrivateKeyHex"].as_str() {
        view.set_static_key_pair(static_key_pair_from_hex(private_key));
    }
    if let Some(token) = setup["qrCode"]["token"].as_str() {
        view.set_valid_token(PairingToken::new(token.to_owned()).unwrap());
    }
    fixtures
}

fn intent_of(connect: &Value) -> ConnectionIntent {
    let purpose = match connect["connectionPurpose"].as_str().unwrap() {
        "control" => ConnectionPurpose::Control,
        "transferData" => ConnectionPurpose::TransferData,
        _ => ConnectionPurpose::Presence,
    };
    ConnectionIntent::builder()
        .connection_purpose(purpose)
        .maybe_transfer_identifier(connect["transferIdentifier"].as_str().map(identifier_of))
        .maybe_stream_index(
            connect["streamIndex"]
                .as_u64()
                .map(|index| StreamIndex::new(index).unwrap()),
        )
        .maybe_pairing_token(
            connect["pairingToken"]
                .as_str()
                .map(|token| PairingToken::new(token.to_owned()).unwrap()),
        )
        .build()
}

fn link_key_of(step: &Value, name_member: &str) -> LinkKey {
    (
        step[name_member].as_str().unwrap().to_owned(),
        step["session"].as_str().unwrap_or_default().to_owned(),
    )
}

struct Link {
    application: Option<FakePairingApplication>,
    script: ScriptedPeer,
    refusal_record: Option<Record>,
    code_exchange: HarnessCodeExchange,
    sends_not_yet_matched: usize,
}

struct PausedHandshake {
    responder: ResponderRun,
    script: ScriptedPeer,
    payload: Vec<u8>,
}

struct Scenario {
    name: String,
    fixtures: Fixtures,
    peers: HashMap<String, StaticKeyPair>,
    links: HashMap<LinkKey, Link>,
    paused: HashMap<LinkKey, PausedHandshake>,
    scan: Option<(ExpectedPeer, ConnectionIntent)>,
    aborted_scan: Option<AbortedScan>,
    codes_of_closed_sessions: HashMap<LinkKey, watch::Receiver<Option<SasCode>>>,
}

struct AbortedScan {
    is_message_three_received: bool,
    failure_kind: &'static str,
}

impl Scenario {
    fn new(case: &Value) -> Self {
        let peers = peers_of(&case["setup"]);
        Self {
            name: case["name"].as_str().unwrap().to_owned(),
            fixtures: fixtures_of(&case["setup"], &peers),
            peers,
            links: HashMap::new(),
            paused: HashMap::new(),
            scan: None,
            aborted_scan: None,
            codes_of_closed_sessions: HashMap::new(),
        }
    }

    async fn play(&mut self, case: &Value) {
        for step in case["steps"].as_array().unwrap() {
            if let Some(local) = step.get("local") {
                self.local(local).await;
            } else if let Some(peer) = step.get("peer") {
                self.peer(peer).await;
            } else {
                self.expect(&step["expect"]).await;
            }
        }
    }

    async fn local(&mut self, step: &Value) {
        if step["action"] == "startPairing" {
            return self.start_scan(step);
        }
        let view = &self.fixtures.trust_view;
        match step["action"].as_str().unwrap() {
            "setVisibility" => view.set_visibility(serde_json::from_value(step["visibility"].clone()).unwrap()),
            "removeTrustedDevice" => view.remove_device(self.peers[step["peer"].as_str().unwrap()].fingerprint()),
            "resetIdentity" => view.reset_identity(),
            "cancelPairing" => self.cancel_pairing(),
            "closePairingScreen" => {
                view.set_pairing_screen_open(false);
                view.consume_token();
            }
            "openPairingScreen" => {
                view.set_pairing_screen_open(true);
                view.set_valid_token(PairingToken::new(step["token"].as_str().unwrap().to_owned()).unwrap());
            }
            "advanceTestClock" => advance(Duration::from_millis(step["milliseconds"].as_u64().unwrap())).await,
            other => panic!("{}: unsupported local action {other}", self.name),
        }
        tokio::task::yield_now().await;
    }

    fn start_scan(&mut self, step: &Value) {
        let expected = self
            .peers
            .values()
            .map(StaticKeyPair::fingerprint)
            .find(|fingerprint| step["qrFingerprint"] == fingerprint.to_lowercase_hex())
            .unwrap();
        let intent = intent_of(&serde_json::json!({
            "connectionPurpose": "control",
            "pairingToken": step["qrToken"],
        }));
        self.scan = Some((ExpectedPeer::Fingerprint(expected), intent));
    }

    async fn listen(&mut self, key: &LinkKey) {
        let (expected, intent) = self.scan.take().unwrap();
        let (mut device, peer_end) = DuplexEnd::pair();
        let mut script = ScriptedPeer::new(peer_end, &self.peers[&key.0], NoiseRole::Responder);
        let initiator = async {
            let fixtures = &self.fixtures;
            let outcome = fixtures.run_initiator_with(&mut device, None, None, expected, intent);
            let outcome = outcome.await;
            drop(device);
            outcome
        };
        let responder = async {
            script.play_responder_until_message_two().await;
            let mut message_three = Vec::new();
            let source = script.end.reader.source_mut();
            source.read_to_end(&mut message_three).await.unwrap();
            message_three
        };
        let (outcome, message_three) = tokio::join!(initiator, responder);
        let Some(SessionError::Handshake(failure)) = outcome.err() else {
            panic!("{}: the handshake did not fail", self.name);
        };
        self.aborted_scan = Some(AbortedScan {
            is_message_three_received: !message_three.is_empty(),
            failure_kind: failure.wire_name(),
        });
    }

    fn cancel_pairing(&self) {
        let applications = self.links.values().filter_map(|link| link.application.as_ref());
        for application in applications.filter(|application| application.shown_code().borrow().is_some()) {
            application.cancel_pairing();
        }
    }

    async fn close(&mut self, key: LinkKey) {
        let Some(mut link) = self.links.remove(&key) else {
            return;
        };
        if let Some(application) = &link.application {
            link.script.end.writer.shutdown().await.unwrap();
            while link.script.read_record_until_closed().await.is_some() {}
            self.codes_of_closed_sessions.insert(key, application.shown_code());
        }
    }

    async fn peer(&mut self, step: &Value) {
        let key = link_key_of(step, "name");
        match step["action"].as_str().unwrap() {
            "connect" => self.connect(step, key).await,
            "listen" => self.listen(&key).await,
            "finishHandshake" => {
                let paused = self.paused.remove(&key).unwrap();
                self.finish(key, paused).await;
            }
            "close" => self.close(key).await,
            "send" => {
                let record = Record::ControlMessage {
                    body: step["json"].as_str().unwrap().as_bytes().to_vec(),
                };
                self.send(&key, &record).await;
                self.links.get_mut(&key).unwrap().sends_not_yet_matched += 1;
            }
            "sendSas" => self.send_nonce(step, &key).await,
            "ping" => self.send(&key, &Record::Ping).await,
            other => panic!("{}: unsupported peer action {other}", self.name),
        }
        tokio::task::yield_now().await;
    }

    async fn send_nonce(&mut self, step: &Value, key: &LinkKey) {
        assert_eq!(
            step["message"], "sasNonce",
            "{}: the harness only plays the initiator",
            self.name
        );
        let link = self.links.get_mut(key).unwrap();
        let nonce = hex_to_bytes(step["nonceHex"].as_str().unwrap()).try_into().unwrap();
        let message = if link.code_exchange.has_commitment() {
            let seed = link.script.take_sas_exchange_seed();
            link.code_exchange.nonce_message(seed, nonce)
        } else {
            let initiator_nonce = SasValue::from_bytes(nonce);
            ControlMessage::SasNonce(SasNonce { initiator_nonce })
        };
        let record = Record::ControlMessage {
            body: message.encode().unwrap(),
        };
        self.send(key, &record).await;
        self.links.get_mut(key).unwrap().sends_not_yet_matched += 1;
    }

    async fn send(&mut self, key: &LinkKey, record: &Record) {
        let link = self.links.get_mut(key).unwrap();
        if link.application.is_none() {
            return;
        }
        let frame = link.script.seal_frame(record);
        link.script
            .end
            .writer
            .write_all(&frame)
            .await
            .unwrap_or_else(|error| panic!("{}: {error} while sending {record:?}", self.name));
    }

    async fn connect(&mut self, step: &Value, key: LinkKey) {
        let (device, peer_end) = DuplexEnd::pair();
        let responder = self.fixtures.spawn_responder(device);
        let mut script = ScriptedPeer::new(peer_end, &self.peers[&key.0], NoiseRole::Initiator);
        script.play_until_message_three().await;
        let paused = PausedHandshake {
            responder,
            script,
            payload: intent_of(step).encode().unwrap(),
        };
        if step["pauseBeforeMessageThree"].as_bool() == Some(true) {
            self.paused.insert(key, paused);
        } else {
            self.finish(key, paused).await;
        }
    }

    async fn finish(&mut self, key: LinkKey, paused: PausedHandshake) {
        let PausedHandshake {
            responder,
            mut script,
            payload,
        } = paused;
        script
            .play_from_message_three(&InitiatorScript::builder().intent_payload(&payload).build())
            .await;
        let (outcome, device) = responder.await.unwrap();
        let first_record = script.read_buffered_record().await;
        let application = match outcome {
            Ok(established) => Some(FakePairingApplication::start(
                self.fixtures.start_connection(established, device),
                self.fixtures.trust_view.clone(),
            )),
            Err(SessionError::RefusedLocally(_)) => None,
            Err(other) => panic!("{}: the handshake failed with {other}", self.name),
        };
        let refusal_record = first_record.filter(|_| application.is_none());
        let link = Link {
            application,
            refusal_record,
            script,
            code_exchange: HarnessCodeExchange::default(),
            sends_not_yet_matched: 0,
        };
        self.links.insert(key, link);
    }

    async fn expect(&mut self, step: &Value) {
        let within = Duration::from_millis(step["withinMilliseconds"].as_u64().unwrap());
        let kind = expectation_kind(step).unwrap();
        if kind == "localState" {
            return self.expect_local_state(&step["localState"], within).await;
        }
        if kind == "handshakeAborted" {
            let aborted = self.aborted_scan.as_ref().unwrap();
            let expected = &step["handshakeAborted"]["messageThreeReceived"];
            assert_eq!(*expected, aborted.is_message_three_received, "{}", self.name);
            return;
        }
        let name = self.name.clone();
        let link = self.links.get_mut(&link_key_of(step, "peer")).unwrap();
        match kind.as_str() {
            "error" => {
                let record = link.next_record(within, &name).await;
                let expected = step["error"]["code"].as_str().unwrap();
                assert_eq!(
                    record.as_ref().and_then(error_code_name).as_deref(),
                    Some(expected),
                    "{name}"
                );
            }
            "sasMessage" => {
                let record = link.next_record(within, &name).await;
                let Some(Record::ControlMessage { body }) = record else {
                    panic!("{name}: {record:?} in place of {}", step["sasMessage"]);
                };
                let message = ControlMessage::decode(&body).unwrap();
                assert_eq!(step["sasMessage"], message.type_name(), "{name}");
                link.code_exchange.receive(&message, &name);
                if matches!(message, ControlMessage::SasReveal(_)) {
                    link.match_deliveries_up_to_the_nonce(within, &name).await;
                }
            }
            "pong" => assert_eq!(link.next_record(within, &name).await, Some(Record::Pong), "{name}"),
            "sessionClosed" => link.expect_closed(within, &name).await,
            "noMessage" => {
                let nothing = timeout(Duration::ZERO, link.script.read_record_until_closed()).await;
                assert!(nothing.is_err(), "{name}: the device sent {nothing:?}");
            }
            _ if step["message"]["type"] == "pairingResult" => {
                let record = link.next_record(within, &name).await;
                let Some(Record::ControlMessage { body }) = record else {
                    panic!("{name}: {record:?} in place of {}", step["message"]);
                };
                assert_eq!(
                    serde_json::from_slice::<Value>(&body).unwrap(),
                    step["message"],
                    "{name}"
                );
            }
            _ => link.expect_delivery(within, &name).await,
        }
    }

    async fn expect_local_state(&self, local_state: &Value, within: Duration) {
        let view = &self.fixtures.trust_view;
        if let Some(trust) = local_state.get("trust") {
            let fingerprint = self.peers[trust["peer"].as_str().unwrap()].fingerprint();
            assert_eq!(
                view.standing_of(&fingerprint),
                standing_of(trust["source"].as_str().unwrap()),
                "{}",
                self.name
            );
        }
        if let Some(failure) = local_state.get("connectionFailure") {
            let aborted = self.aborted_scan.as_ref().unwrap();
            assert_eq!(failure["failureKind"], aborted.failure_kind, "{}", self.name);
        }
        if let Some(shown) = local_state.get("shownCode") {
            self.expect_shown_code(shown, within).await;
        }
        if let Some(unknown_sessions) = local_state.get("unknownSessions") {
            let limits = &self.fixtures.connection_limits;
            let expected = (
                unknown_sessions["count"].as_u64().unwrap(),
                unknown_sessions["tokenAdmitted"].as_u64().unwrap_or(0),
            );
            let observed = || {
                (
                    limits.unknown_session_count() as u64,
                    limits.token_session_count() as u64,
                )
            };
            let reached = timeout(within, async {
                while observed() != expected {
                    sleep(Duration::from_millis(1)).await;
                }
            })
            .await;
            assert!(reached.is_ok(), "{}: {:?} unknown sessions", self.name, observed());
        }
    }

    async fn expect_shown_code(&self, shown: &Value, within: Duration) {
        if shown["shown"] == false {
            let code = &self.codes_of_closed_sessions[&link_key_of(shown, "peer")];
            assert!(code.borrow().is_none(), "{}", self.name);
            return;
        }
        let link = &self.links[&link_key_of(shown, "peer")];
        let mut shown_code = link.application.as_ref().unwrap().shown_code();
        let code = timeout(within, shown_code.wait_for(Option::is_some))
            .await
            .unwrap_or_else(|_| panic!("{}: the device shows no code", self.name))
            .unwrap();
        assert!(*code == link.code_exchange.computed_code(), "{}", self.name);
    }
}

impl Link {
    async fn next_record(&mut self, within: Duration, name: &str) -> Option<Record> {
        if let Some(record) = self.refusal_record.take() {
            return Some(record);
        }
        let next_other_than_ping = async {
            loop {
                match self.script.read_record_until_closed().await {
                    Some(Record::Ping) => {}
                    other => return other,
                }
            }
        };
        timeout(within, next_other_than_ping)
            .await
            .unwrap_or_else(|_| panic!("{name}: no record and no close within {within:?}"))
    }

    async fn expect_closed(&mut self, within: Duration, name: &str) {
        if self.application.is_none() {
            assert!(self.refusal_record.is_none(), "{name}: unread record before the close");
            return;
        }
        assert_eq!(self.next_record(within, name).await, None, "{name}");
    }

    async fn expect_delivery(&mut self, within: Duration, name: &str) {
        if self.sends_not_yet_matched > 0 {
            self.match_next_delivery(within, name).await;
        }
    }

    async fn match_deliveries_up_to_the_nonce(&mut self, within: Duration, name: &str) {
        while !matches!(
            self.match_next_delivery(within, name).await,
            ControlMessage::SasNonce(_)
        ) {}
    }

    async fn match_next_delivery(&mut self, within: Duration, name: &str) -> ControlMessage {
        self.sends_not_yet_matched = self
            .sends_not_yet_matched
            .checked_sub(1)
            .unwrap_or_else(|| panic!("{name}: a delivery that no send accounts for"));
        let application = self
            .application
            .as_mut()
            .unwrap_or_else(|| panic!("{name}: a message was expected on a refused session"));
        let delivered = timeout(within, application.next_delivered())
            .await
            .unwrap_or_else(|_| panic!("{name}: the message was not delivered to the application"));
        let Some(SessionInbound::Message(message)) = delivered else {
            panic!("{name}: {delivered:?}");
        };
        message
    }
}

fn error_code_name(record: &Record) -> Option<String> {
    let Record::ControlMessage { body } = record else {
        return None;
    };
    match ControlMessage::decode(body) {
        Ok(ControlMessage::Error(error)) => serde_json::to_value(error.code)
            .ok()
            .and_then(|code| code.as_str().map(str::to_owned)),
        _ => None,
    }
}

async fn play_decided_scenarios(relative_path: &str, is_decided: fn(&Value) -> bool) -> usize {
    let cases: Vec<Value> = read_vector_cases(relative_path)
        .into_iter()
        .filter(is_decided_by_the_session)
        .filter(is_decided)
        .collect();
    for case in &cases {
        Scenario::new(case).play(case).await;
    }
    cases.len()
}

#[tokio::test(start_paused = true)]
async fn every_trust_scenario_that_the_session_decides_ends_as_the_vector_says() {
    assert_eq!(
        play_decided_scenarios("scenarios/trust.json", |_| true).await,
        EXPECTED_TRUST_SCENARIO_COUNT
    );
}

#[tokio::test(start_paused = true)]
async fn every_pairing_scenario_that_the_session_and_a_token_holding_application_decide_ends_as_the_vector_says() {
    assert_eq!(
        play_decided_scenarios("scenarios/pairing.json", |case| {
            !needs_the_pairing_engine(case) && !starts_pairing_itself(case)
        })
        .await,
        EXPECTED_PAIRING_SCENARIO_COUNT
    );
}

#[tokio::test(start_paused = true)]
async fn every_own_key_scenario_is_decided_by_the_session_and_ends_as_the_vector_says() {
    let relative_path = "scenarios/own-key.json";
    assert_eq!(read_vector_cases(relative_path).len(), EXPECTED_OWN_KEY_SCENARIO_COUNT);
    assert_eq!(
        play_decided_scenarios(relative_path, |_| true).await,
        EXPECTED_OWN_KEY_SCENARIO_COUNT
    );
}

#[tokio::test(start_paused = true)]
async fn the_listed_cases_of_the_new_pairing_files_end_as_the_vectors_say_and_the_others_wait() {
    for (relative_path, played_here, waiting) in NEW_PAIRING_FILES {
        let cases = read_vector_cases(relative_path);
        assert_eq!(cases.len() - played_here.len(), waiting, "{relative_path}");
        for case in played_here.iter().map(|index| &cases[*index]) {
            Scenario::new(case).play(case).await;
        }
    }
}
