use std::time::Duration;

use futures::StreamExt;
use serde_json::Value;
use tokio::time::timeout;
use wdt_crypto::NoiseRole;
use wdt_protocol::{ControlMessage, ErrorCode, Record};

use super::scripted_peer::{DuplexEnd, Fixtures, InitiatorScript, ScriptedPeer};
use crate::test_support::{key_pair, read_vector_cases};
use crate::{
    ConnectionIntent, EstablishedHandshake, ExpectedPeer, PeerStanding, SessionConnection, SessionError,
    SessionInbound, SessionInboundStream,
};

fn text_of<'case>(case: &'case Value, member: &str) -> &'case str {
    case[member].as_str().unwrap()
}

fn trusting_fixtures() -> Fixtures {
    let fixtures = Fixtures::everyone_visible();
    fixtures
        .trust_view
        .set_standing(key_pair(1).fingerprint(), PeerStanding::TrustedByPairing);
    fixtures
}

struct Handshake {
    fixtures: Fixtures,
    outcome: Result<EstablishedHandshake, SessionError>,
    device: DuplexEnd,
    script: ScriptedPeer,
}

async fn handshake_receiving(sender: &str, first_record_json: Option<&str>) -> Handshake {
    let fixtures = trusting_fixtures();
    if sender == "initiator" {
        let payload = ConnectionIntent::control().encode().unwrap();
        let script = InitiatorScript::builder()
            .intent_payload(&payload)
            .maybe_device_hello_json(first_record_json)
            .build();
        let run = fixtures.run_responder_against_script(&key_pair(1), &script).await;
        return Handshake {
            fixtures,
            outcome: run.outcome,
            device: run.device,
            script: run.script,
        };
    }
    let (mut device, peer_end) = DuplexEnd::pair();
    let mut script = ScriptedPeer::new(peer_end, &key_pair(2), NoiseRole::Responder);
    let expected_peer = ExpectedPeer::Fingerprint(key_pair(2).fingerprint());
    let (outcome, ()) = tokio::join!(
        fixtures.run_initiator(&mut device, expected_peer, ConnectionIntent::control()),
        async {
            match first_record_json {
                Some(json) => script.play_responder_with(json).await,
                None => script.play_responder().await,
            }
        }
    );
    let _device_hello = script.read_record().await;
    Handshake {
        fixtures,
        outcome,
        device,
        script,
    }
}

fn outcome_name(outcome: &Result<EstablishedHandshake, SessionError>) -> String {
    match outcome {
        Ok(_) => "established".to_owned(),
        Err(SessionError::ProtocolViolation) => "protocolViolation".to_owned(),
        Err(SessionError::RefusedByPeer(code)) => format!("refused with {code:?}"),
        Err(other) => other.to_string(),
    }
}

fn expected_outcome_of_first_record(case: &Value) -> String {
    let is_error = text_of(case, "schema") == "error.schema.json";
    match text_of(case, "expected") {
        "valid" if is_error => {
            let body: Value = serde_json::from_str(text_of(case, "json")).unwrap();
            let code: ErrorCode = serde_json::from_value(body["code"].clone()).unwrap();
            format!("refused with {code:?}")
        }
        "valid" => "established".to_owned(),
        "handledAsInternalError" => format!("refused with {:?}", ErrorCode::InternalError),
        other => other.to_owned(),
    }
}

async fn check_first_record(case: &Value) {
    let name = text_of(case, "name");
    let mut handshake = handshake_receiving(text_of(case, "sender"), Some(text_of(case, "json"))).await;

    assert_eq!(
        outcome_name(&handshake.outcome),
        expected_outcome_of_first_record(case),
        "{name}"
    );
    drop(handshake.device);
    assert_eq!(
        handshake.script.read_record_until_closed().await,
        None,
        "{name}: something was sent after the device details"
    );
}

async fn next_answer_code(script: &mut ScriptedPeer) -> ErrorCode {
    let record = timeout(Duration::from_secs(1), script.read_record()).await.unwrap();
    let Record::ControlMessage { body } = record else {
        panic!("unexpected {record:?}");
    };
    match ControlMessage::decode(&body) {
        Ok(ControlMessage::Error(error)) => error.code,
        other => panic!("unexpected {other:?}"),
    }
}

async fn established(sender: &str) -> (SessionConnection, SessionInboundStream, ScriptedPeer) {
    let handshake = handshake_receiving(sender, None).await;
    let mut connection = handshake
        .fixtures
        .start_connection(handshake.outcome.unwrap(), handshake.device);
    let inbound = connection.subscribe().unwrap();
    (connection, inbound, handshake.script)
}

async fn check_later_record(case: &Value) {
    let name = text_of(case, "name");
    let (_connection, mut inbound, mut script) = established(text_of(case, "sender")).await;
    let record = Record::ControlMessage {
        body: text_of(case, "json").as_bytes().to_vec(),
    };
    let frame = script.seal_frame(&record);
    script.end.write_bytes(&frame).await;

    match (text_of(case, "schema"), text_of(case, "expected")) {
        ("error.schema.json", "valid") => {
            let item = timeout(Duration::from_secs(1), inbound.next()).await.unwrap();
            assert!(
                matches!(item, Some(SessionInbound::Message(ControlMessage::Error(_)))),
                "{name}: {item:?}"
            );
        }
        (_, "valid") => assert_eq!(
            next_answer_code(&mut script).await,
            ErrorCode::UnexpectedMessage,
            "{name}"
        ),
        (_, "malformedMessage") => assert_eq!(
            next_answer_code(&mut script).await,
            ErrorCode::MalformedMessage,
            "{name}"
        ),
        other => panic!("{name}: unexpected {other:?}"),
    }
}

#[tokio::test(start_paused = true)]
async fn every_first_record_vector_passes_through_the_handshake_and_the_reader() {
    let cases = read_vector_cases("messages/first-record.json");
    for case in &cases {
        match text_of(case, "recordPosition") {
            "first" => check_first_record(case).await,
            _ => check_later_record(case).await,
        }
    }
    assert_eq!(cases.len(), 25);
}
