use std::collections::HashMap;
use std::sync::Arc;
use std::time::Duration;

use futures::StreamExt;
use serde_json::Value;
use tokio::io::AsyncWriteExt;
use tokio::time::{advance, timeout};
use tokio_stream::wrappers::ReceiverStream;
use wdt_crypto::StaticKeyPair;
use wdt_protocol::{ControlMessage, PresenceVisibility, Record, UuidIdentifier};

use super::scripted_peer::{Fixtures, InitiatorScript, ScriptedPeer};
use crate::test_support::{read_vector_cases, static_key_pair_from_hex};
use crate::{
    ConnectionIntent, ConnectionPurpose, LocalTrustView, PeerStanding, SessionConnection, SessionError, SessionInbound,
    StreamIndex,
};

const DECIDED_EXPECTATIONS: [&str; 5] = ["error", "sessionClosed", "pong", "noMessage", "message"];
const EXPECTED_SCENARIO_COUNT: usize = 40;
const SCENARIO_DEFERRED_TO_THE_DIRECTION_CHECK: &str = "A message that only the receiver sends";

fn expectation_kind(step: &Value) -> Option<String> {
    step.get("expect")?
        .as_object()?
        .keys()
        .find(|member| !["peer", "withinMilliseconds"].contains(&member.as_str()))
        .cloned()
}

fn is_decided_by_the_session(case: &Value) -> bool {
    let steps = case["steps"].as_array().unwrap();
    let connect_count = steps.iter().filter(|step| step["peer"]["action"] == "connect").count();
    let expectations_are_decided = steps
        .iter()
        .filter_map(expectation_kind)
        .all(|kind| DECIDED_EXPECTATIONS.contains(&kind.as_str()));
    let resets_identity = steps.iter().any(|step| step["local"]["action"] == "resetIdentity");
    let is_deferred = case["name"]
        .as_str()
        .is_some_and(|name| name.starts_with(SCENARIO_DEFERRED_TO_THE_DIRECTION_CHECK));
    connect_count == 1 && expectations_are_decided && !resets_identity && !is_deferred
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

fn fixtures_of(setup: &Value, peers: &HashMap<String, StaticKeyPair>) -> Fixtures {
    let fixtures = Fixtures::everyone_visible();
    let view = &fixtures.trust_view;
    view.set_visibility(serde_json::from_value::<PresenceVisibility>(setup["visibility"].clone()).unwrap());
    view.set_pairing_screen_open(setup["pairingScreenOpen"].as_bool().unwrap());
    for entry in setup["trustStore"].as_array().unwrap() {
        let standing = match entry["source"].as_str().unwrap() {
            "pairing" => PeerStanding::TrustedByPairing,
            _ => PeerStanding::TrustedFromOffer,
        };
        view.set_standing(peers[entry["peer"].as_str().unwrap()].fingerprint(), standing);
    }
    for transfer in setup["transfers"].as_array().unwrap() {
        if transfer["status"] == "unfinished" {
            view.accept_transfer_with_identifier(
                peers[transfer["peer"].as_str().unwrap()].fingerprint(),
                identifier_of(transfer["transferIdentifier"].as_str().unwrap()),
            );
        }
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
        .build()
}

struct EstablishedLink {
    _connection: SessionConnection,
    inbound: ReceiverStream<SessionInbound>,
}

enum Link {
    Established(Box<EstablishedLink>),
    RefusedBeforeEstablishment,
}

struct Scenario {
    name: String,
    fixtures: Fixtures,
    peers: HashMap<String, StaticKeyPair>,
    link: Option<Link>,
    script: Option<ScriptedPeer>,
    refusal_record: Option<Record>,
    sends_not_yet_matched: usize,
}

impl Scenario {
    fn new(case: &Value) -> Self {
        let peers = peers_of(&case["setup"]);
        Self {
            name: case["name"].as_str().unwrap().to_owned(),
            fixtures: fixtures_of(&case["setup"], &peers),
            peers,
            link: None,
            script: None,
            refusal_record: None,
            sends_not_yet_matched: 0,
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
        match step["action"].as_str().unwrap() {
            "setVisibility" => self
                .fixtures
                .trust_view
                .set_visibility(serde_json::from_value(step["visibility"].clone()).unwrap()),
            "removeTrustedDevice" => self
                .fixtures
                .trust_view
                .remove_device(self.peers[step["peer"].as_str().unwrap()].fingerprint()),
            "advanceTestClock" => {
                advance(Duration::from_millis(step["milliseconds"].as_u64().unwrap())).await;
                tokio::task::yield_now().await;
            }
            other => panic!("{}: unsupported local action {other}", self.name),
        }
    }

    async fn peer(&mut self, step: &Value) {
        match step["action"].as_str().unwrap() {
            "connect" => self.connect(step).await,
            "send" => {
                let record = Record::ControlMessage {
                    body: step["json"].as_str().unwrap().as_bytes().to_vec(),
                };
                self.send(&record).await;
                self.sends_not_yet_matched += 1;
            }
            "ping" => self.send(&Record::Ping).await,
            other => panic!("{}: unsupported peer action {other}", self.name),
        }
    }

    async fn send(&mut self, record: &Record) {
        if matches!(self.link, Some(Link::RefusedBeforeEstablishment)) {
            return;
        }
        let script = self.script.as_mut().unwrap();
        let frame = script.seal_frame(record);
        script
            .end
            .writer
            .write_all(&frame)
            .await
            .unwrap_or_else(|error| panic!("{}: {error} while sending {record:?}", self.name));
        tokio::task::yield_now().await;
    }

    async fn connect(&mut self, step: &Value) {
        let keys = &self.peers[step["name"].as_str().unwrap()];
        let payload = intent_of(step).encode().unwrap();
        let script = InitiatorScript::builder().intent_payload(&payload).build();
        let run = self.fixtures.run_responder_against_script(keys, &script).await;
        self.script = Some(run.script);
        match run.outcome {
            Ok(established) => {
                let trust_view: Arc<dyn LocalTrustView> = self.fixtures.trust_view.clone();
                let mut connection = SessionConnection::start(
                    established,
                    run.device.reader,
                    run.device.writer,
                    &trust_view,
                    &self.fixtures.connection_limits,
                );
                let inbound = connection.subscribe().unwrap();
                tokio::task::yield_now().await;
                self.link = Some(Link::Established(Box::new(EstablishedLink {
                    _connection: connection,
                    inbound,
                })));
            }
            Err(SessionError::RefusedLocally(_)) => {
                self.refusal_record = run.first_record;
                self.link = Some(Link::RefusedBeforeEstablishment);
            }
            Err(other) => panic!("{}: the handshake failed with {other}", self.name),
        }
    }

    async fn next_record(&mut self, within: Duration) -> Option<Record> {
        if let Some(record) = self.refusal_record.take() {
            return Some(record);
        }
        let script = self.script.as_mut().unwrap();
        timeout(within, script.read_record_until_closed())
            .await
            .unwrap_or_else(|_| panic!("{}: no record and no close within {within:?}", self.name))
    }

    async fn expect(&mut self, step: &Value) {
        let within = Duration::from_millis(step["withinMilliseconds"].as_u64().unwrap());
        let kind = expectation_kind(&serde_json::json!({ "expect": step })).unwrap();
        match kind.as_str() {
            "error" => {
                let record = self.next_record(within).await;
                let expected = step["error"]["code"].as_str().unwrap();
                let observed = record.as_ref().and_then(error_code_name);
                assert_eq!(observed.as_deref(), Some(expected), "{}", self.name);
            }
            "pong" => assert_eq!(self.next_record(within).await, Some(Record::Pong), "{}", self.name),
            "sessionClosed" => self.expect_closed(within).await,
            "noMessage" => {
                let script = self.script.as_mut().unwrap();
                let nothing = timeout(Duration::ZERO, script.read_record_until_closed()).await;
                assert!(nothing.is_err(), "{}: the device sent {nothing:?}", self.name);
            }
            _ => self.expect_delivery(within).await,
        }
    }

    async fn expect_closed(&mut self, within: Duration) {
        if let Some(Link::RefusedBeforeEstablishment) = self.link {
            assert!(
                self.refusal_record.is_none(),
                "{}: unread record before the close",
                self.name
            );
            return;
        }
        assert_eq!(self.next_record(within).await, None, "{}", self.name);
    }

    async fn expect_delivery(&mut self, within: Duration) {
        if self.sends_not_yet_matched == 0 {
            return;
        }
        self.sends_not_yet_matched -= 1;
        let Some(Link::Established(established)) = self.link.as_mut() else {
            panic!("{}: a message was expected on a refused session", self.name);
        };
        let delivered = timeout(within, established.inbound.next()).await.unwrap_or_else(|_| {
            panic!("{}: the message was not delivered to the application", self.name);
        });
        assert!(
            matches!(delivered, Some(SessionInbound::Message(_))),
            "{}: {delivered:?}",
            self.name
        );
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

#[tokio::test(start_paused = true)]
async fn every_trust_scenario_that_the_session_decides_ends_as_the_vector_says() {
    let cases: Vec<Value> = read_vector_cases("scenarios/trust.json")
        .into_iter()
        .filter(is_decided_by_the_session)
        .collect();
    assert_eq!(cases.len(), EXPECTED_SCENARIO_COUNT);
    for case in &cases {
        Scenario::new(case).play(case).await;
    }
}
