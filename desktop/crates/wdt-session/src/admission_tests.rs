use std::sync::Arc;
use std::time::Duration;

use futures::StreamExt;
use tokio::time::timeout;
use wdt_crypto::{DeviceFingerprint, NoiseRole};
use wdt_protocol::{ControlMessage, ErrorCode, PairingToken, Record, UuidIdentifier};

use crate::conformance_tests::scripted_peer::{DuplexEnd, Fixtures, InitiatorScript, RESPONDER_ANSWER, ScriptedPeer};
use crate::test_support::{key_pair, read_vector_cases, sample_device_hello};
use crate::{
    ClosingStranger, ConnectionIntent, ConnectionPurpose, DuplicateKey, ExpectedPeer, PeerStanding, ResponderHandshake,
    SessionConnection, SessionEndReason, SessionError, SessionInbound, SessionInboundStream,
};

const SHOWN_TOKEN: &str = "JBSWY3DPEHPK3PXPJBSWY3DPEE";
const OTHER_TOKEN: &str = "JBSWY3DPEHPK3PXPJBSWY3DPEA";
const CANCEL_JSON: &str =
    r#"{"type":"transferCancel","transferIdentifier":"6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b","reason":"userRequested"}"#;

fn control_intent_with(token: Option<&str>) -> ConnectionIntent {
    ConnectionIntent::builder()
        .connection_purpose(ConnectionPurpose::Control)
        .maybe_pairing_token(token.map(|text| PairingToken::new(text.to_owned()).unwrap()))
        .build()
}

fn presence_intent() -> ConnectionIntent {
    ConnectionIntent::builder()
        .connection_purpose(ConnectionPurpose::Presence)
        .build()
}

struct Opened {
    connection: Option<SessionConnection>,
    inbound: Option<SessionInboundStream>,
    script: ScriptedPeer,
    refusal: Option<ErrorCode>,
}

async fn open(fixtures: &Fixtures, key_seed: u8, intent: &ConnectionIntent) -> Opened {
    let payload = intent.encode().unwrap();
    let script = InitiatorScript::builder().intent_payload(&payload).build();
    let run = fixtures
        .run_responder_against_script(&key_pair(key_seed), &script)
        .await;
    match run.outcome {
        Ok(established) => {
            let mut connection = fixtures.start_connection(established, run.device);
            let inbound = connection.subscribe();
            tokio::task::yield_now().await;
            Opened {
                connection: Some(connection),
                inbound,
                script: run.script,
                refusal: None,
            }
        }
        Err(SessionError::RefusedLocally(code)) => Opened {
            connection: None,
            inbound: None,
            script: run.script,
            refusal: Some(code),
        },
        Err(other) => panic!("the handshake failed with {other}"),
    }
}

async fn open_outgoing(fixtures: &Fixtures) -> Opened {
    let (mut device, peer_end) = DuplexEnd::pair();
    let mut script = ScriptedPeer::new(peer_end, &key_pair(2), NoiseRole::Responder);
    let expected_peer = ExpectedPeer::Fingerprint(key_pair(2).fingerprint());
    let (outcome, ()) = tokio::join!(
        fixtures.run_initiator(&mut device, expected_peer, control_intent_with(None)),
        script.play_responder()
    );
    let _device_hello = script.read_record().await;
    let mut connection = fixtures.start_connection(outcome.unwrap(), device);
    let inbound = connection.subscribe();
    tokio::task::yield_now().await;
    Opened {
        connection: Some(connection),
        inbound,
        script,
        refusal: None,
    }
}

async fn send_from_peer(opened: &mut Opened, record: &Record) {
    let frame = opened.script.seal_frame(record);
    opened.script.end.write_bytes(&frame).await;
}

fn control_record(text: &str) -> Record {
    Record::ControlMessage {
        body: text.as_bytes().to_vec(),
    }
}

async fn next_inbound(opened: &mut Opened) -> SessionInbound {
    let inbound = opened.inbound.as_mut().unwrap();
    timeout(Duration::from_secs(300), inbound.next())
        .await
        .unwrap()
        .unwrap()
}

fn message_of(record: Option<Record>) -> Option<ControlMessage> {
    let Some(Record::ControlMessage { body }) = record else {
        return None;
    };
    ControlMessage::decode(&body).ok()
}

fn error_code_of(record: Option<Record>) -> Option<ErrorCode> {
    match message_of(record) {
        Some(ControlMessage::Error(error)) => Some(error.code),
        _ => None,
    }
}

fn fixtures_showing_the_token() -> Fixtures {
    let fixtures = Fixtures::everyone_visible();
    fixtures
        .trust_view
        .set_valid_token(PairingToken::new(SHOWN_TOKEN.to_owned()).unwrap());
    fixtures
}

#[tokio::test(start_paused = true)]
async fn a_valid_token_in_the_intent_is_admitted_beyond_the_four_unknown_slots_and_not_counted() {
    let fixtures = fixtures_showing_the_token();
    let mut held = Vec::new();
    for key_seed in 11..=14 {
        held.push(open(&fixtures, key_seed, &control_intent_with(None)).await);
    }

    let scanner = open(&fixtures, 15, &control_intent_with(Some(SHOWN_TOKEN))).await;
    let ordinary = open(&fixtures, 16, &control_intent_with(None)).await;
    let wrong_token = open(&fixtures, 17, &control_intent_with(Some(OTHER_TOKEN))).await;

    assert_eq!(scanner.refusal, None);
    assert_eq!(ordinary.refusal, Some(ErrorCode::LimitExceeded));
    assert_eq!(wrong_token.refusal, Some(ErrorCode::LimitExceeded));
    assert_eq!(fixtures.connection_limits.unknown_session_count(), 4);
}

#[tokio::test(start_paused = true)]
async fn a_token_admitted_session_that_requests_with_another_token_gets_pairing_rejected_and_the_token_stays_valid() {
    let fixtures = fixtures_showing_the_token();
    let mut scanner = open(&fixtures, 15, &control_intent_with(Some(SHOWN_TOKEN))).await;
    let request = format!(r#"{{"type":"pairingRequest","pairingToken":"{OTHER_TOKEN}"}}"#);

    let frame = scanner.script.seal_frame(&Record::ControlMessage {
        body: request.into_bytes(),
    });
    scanner.script.end.write_bytes(&frame).await;

    let answer = message_of(scanner.script.read_record_until_closed().await);
    let Some(ControlMessage::PairingResult(result)) = answer else {
        panic!("no pairingResult: {answer:?}");
    };
    assert!(!result.trusted);
    assert_eq!(
        serde_json::to_value(result.failure_reason).unwrap(),
        serde_json::json!("pairingRejected")
    );
    assert!(fixtures.trust_view.is_token_still_valid());
    assert_eq!(scanner.script.read_record_until_closed().await, None);
    assert_eq!(
        next_inbound(&mut scanner).await,
        SessionInbound::Ended(SessionEndReason::PairingFinished)
    );
    assert_eq!(fixtures.connection_limits.token_session_count(), 0);
}

#[tokio::test(start_paused = true)]
async fn a_handshake_that_raced_an_identity_reset_is_refused_with_untrusted_peer_at_the_responder_check() {
    let fixtures = Fixtures::everyone_visible();
    let (device, peer_end) = DuplexEnd::pair();
    let responder = fixtures.spawn_responder(device);
    let mut script = ScriptedPeer::new(peer_end, &key_pair(21), NoiseRole::Initiator);
    script.play_until_message_three().await;

    fixtures.trust_view.reset_identity();
    let payload = control_intent_with(None).encode().unwrap();
    script
        .play_from_message_three(&InitiatorScript::builder().intent_payload(&payload).build())
        .await;
    let (outcome, _device) = responder.await.unwrap();

    assert!(matches!(
        outcome,
        Err(SessionError::RefusedLocally(ErrorCode::UntrustedPeer))
    ));
    assert_eq!(
        error_code_of(script.read_record_until_closed().await),
        Some(ErrorCode::UntrustedPeer)
    );
}

#[tokio::test(start_paused = true)]
async fn an_identity_reset_closes_an_unknown_session_and_frees_its_slot() {
    let fixtures = Fixtures::everyone_visible();
    let mut unknown = open(&fixtures, 22, &control_intent_with(None)).await;
    assert_eq!(fixtures.connection_limits.unknown_session_count(), 1);

    fixtures.trust_view.reset_identity();

    assert_eq!(
        next_inbound(&mut unknown).await,
        SessionInbound::Ended(SessionEndReason::RefusedLocally(ErrorCode::UntrustedPeer))
    );
    assert_eq!(
        error_code_of(unknown.script.read_record_until_closed().await),
        Some(ErrorCode::UntrustedPeer)
    );
    tokio::task::yield_now().await;
    assert_eq!(fixtures.connection_limits.unknown_session_count(), 0);
}

#[tokio::test(start_paused = true)]
async fn a_newer_presence_session_of_the_same_initiator_supersedes_the_older_one() {
    let fixtures = Fixtures::everyone_visible();
    fixtures
        .trust_view
        .set_standing(key_pair(1).fingerprint(), PeerStanding::TrustedByPairing);
    let mut older = open(&fixtures, 1, &presence_intent()).await;

    let _newer = open(&fixtures, 1, &presence_intent()).await;

    assert_eq!(
        next_inbound(&mut older).await,
        SessionInbound::Ended(SessionEndReason::Superseded)
    );
    assert_eq!(fixtures.session_registry.session_count(&key_pair(1).fingerprint()), 1);
}

#[tokio::test(start_paused = true)]
async fn the_writer_sends_untrusted_peer_in_place_of_a_record_once_the_standing_is_lost() {
    let fixtures = Fixtures::everyone_visible();
    fixtures
        .trust_view
        .set_standing(key_pair(1).fingerprint(), PeerStanding::TrustedByPairing);
    let mut trusted = open(&fixtures, 1, &presence_intent()).await;

    fixtures
        .trust_view
        .set_standing(key_pair(1).fingerprint(), PeerStanding::Unknown);
    let connection = trusted.connection.as_ref().unwrap();
    connection.send_record(Record::Pong).await.unwrap();

    assert_eq!(
        error_code_of(trusted.script.read_record_until_closed().await),
        Some(ErrorCode::UntrustedPeer)
    );
    assert_eq!(trusted.script.read_record_until_closed().await, None);
}

#[tokio::test(start_paused = true)]
async fn a_second_outgoing_control_session_leaves_the_first_one_bound_by_its_sent_message_open() {
    let fixtures = Fixtures::everyone_visible();
    fixtures
        .trust_view
        .set_standing(key_pair(2).fingerprint(), PeerStanding::TrustedByPairing);
    let mut first = open_outgoing(&fixtures).await;
    let cancel = ControlMessage::decode(CANCEL_JSON.as_bytes()).unwrap();
    first.connection.as_ref().unwrap().send_message(&cancel).await.unwrap();
    assert_eq!(message_of(Some(first.script.read_record().await)), Some(cancel.clone()));

    let mut second = open_outgoing(&fixtures).await;
    send_from_peer(&mut first, &Record::Ping).await;
    send_from_peer(&mut second, &Record::Ping).await;

    assert_eq!(first.script.read_record().await, Record::Pong);
    assert_eq!(second.script.read_record().await, Record::Pong);
    assert_eq!(fixtures.session_registry.session_count(&key_pair(2).fingerprint()), 2);
    send_from_peer(&mut first, &control_record(CANCEL_JSON)).await;
    assert_eq!(next_inbound(&mut first).await, SessionInbound::Message(cancel));
}

#[tokio::test(start_paused = true)]
async fn an_unbound_initiator_session_answers_the_binding_messages_of_the_vector_and_stays_open() {
    let case = read_vector_cases("scenarios/trust.json")
        .into_iter()
        .find(|case| case.to_string().contains("connectToPeer"))
        .unwrap();
    let fixtures = Fixtures::everyone_visible();
    fixtures
        .trust_view
        .set_standing(key_pair(2).fingerprint(), PeerStanding::TrustedByPairing);
    let mut outgoing = open_outgoing(&fixtures).await;

    for step in case["steps"].as_array().unwrap() {
        if let Some(sent) = step["peer"]["json"].as_str() {
            send_from_peer(&mut outgoing, &control_record(sent)).await;
        } else if step["peer"]["action"] == "ping" {
            send_from_peer(&mut outgoing, &Record::Ping).await;
        } else if let Some(code) = step["expect"]["error"]["code"].as_str() {
            let answer = error_code_of(Some(outgoing.script.read_record().await));
            assert_eq!(serde_json::to_value(answer).unwrap(), serde_json::json!(code));
        } else if step["expect"]["pong"] == true {
            assert_eq!(outgoing.script.read_record().await, Record::Pong);
        }
    }
}

#[tokio::test(start_paused = true)]
async fn a_trusted_device_removed_after_the_trust_check_and_before_the_session_starts_loses_the_session() {
    let fixtures = Fixtures::everyone_visible();
    fixtures
        .trust_view
        .set_standing(key_pair(1).fingerprint(), PeerStanding::TrustedByPairing);
    let payload = presence_intent().encode().unwrap();
    let script = InitiatorScript::builder().intent_payload(&payload).build();
    let mut run = fixtures.run_responder_against_script(&key_pair(1), &script).await;
    let established = run.outcome.unwrap();

    fixtures.trust_view.remove_device(key_pair(1).fingerprint());
    let mut connection = fixtures.start_connection(established, run.device);
    let mut inbound = connection.subscribe().unwrap();

    assert_eq!(
        error_code_of(run.script.read_record_until_closed().await),
        Some(ErrorCode::UntrustedPeer)
    );
    assert_eq!(
        timeout(Duration::from_secs(300), inbound.next()).await.unwrap(),
        Some(SessionInbound::Ended(SessionEndReason::RefusedLocally(
            ErrorCode::UntrustedPeer
        )))
    );
}

#[tokio::test(start_paused = true)]
async fn a_token_admitted_session_closes_right_after_the_application_sends_pairing_result_false() {
    let fixtures = fixtures_showing_the_token();
    let mut scanner = open(&fixtures, 15, &control_intent_with(Some(SHOWN_TOKEN))).await;
    let request = format!(r#"{{"type":"pairingRequest","pairingToken":"{SHOWN_TOKEN}"}}"#);
    send_from_peer(&mut scanner, &control_record(&request)).await;
    assert!(matches!(
        next_inbound(&mut scanner).await,
        SessionInbound::Message(ControlMessage::PairingRequest(_))
    ));
    let cancelled =
        ControlMessage::decode(br#"{"type":"pairingResult","trusted":false,"failureReason":"cancelled"}"#).unwrap();

    scanner
        .connection
        .as_ref()
        .unwrap()
        .send_message(&cancelled)
        .await
        .unwrap();

    assert_eq!(
        message_of(scanner.script.read_record_until_closed().await),
        Some(cancelled)
    );
    assert_eq!(scanner.script.read_record_until_closed().await, None);
    assert_eq!(
        next_inbound(&mut scanner).await,
        SessionInbound::Ended(SessionEndReason::PairingFinished)
    );
    assert_eq!(fixtures.connection_limits.token_session_count(), 0);
}

#[tokio::test(start_paused = true)]
async fn an_outgoing_session_whose_sent_binding_loses_the_duplicate_rule_closes_itself() {
    let fixtures = Fixtures::everyone_visible();
    let peer = key_pair(2).fingerprint();
    fixtures.trust_view.set_standing(peer, PeerStanding::TrustedByPairing);
    let smaller_initiator = (100..=u8::MAX)
        .map(|seed| DeviceFingerprint::of_public_key(&[seed; 32]))
        .find(|candidate| candidate.as_bytes() < key_pair(1).fingerprint().as_bytes())
        .unwrap();
    let transfer = UuidIdentifier::new("6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b".to_owned()).unwrap();
    let (_surviving, _surviving_signal) = fixtures
        .session_registry
        .register(peer, smaller_initiator, Some(DuplicateKey::ControlOfTransfer(transfer)))
        .unwrap();
    let mut outgoing = open_outgoing(&fixtures).await;
    let cancel = ControlMessage::decode(CANCEL_JSON.as_bytes()).unwrap();

    let sent = outgoing.connection.as_ref().unwrap().send_message(&cancel).await;

    assert!(matches!(sent, Err(SessionError::SessionClosed)));
    assert_eq!(
        error_code_of(outgoing.script.read_record_until_closed().await),
        Some(ErrorCode::DuplicateSession)
    );
    assert_eq!(outgoing.script.read_record_until_closed().await, None);
    assert_eq!(
        next_inbound(&mut outgoing).await,
        SessionInbound::Ended(SessionEndReason::RefusedLocally(ErrorCode::DuplicateSession))
    );
    assert_eq!(fixtures.session_registry.session_count(&peer), 1);
}

#[tokio::test(start_paused = true)]
async fn a_session_whose_standing_dropped_answers_no_further_record_of_any_kind() {
    let fixtures = Fixtures::everyone_visible();
    fixtures
        .trust_view
        .set_standing(key_pair(1).fingerprint(), PeerStanding::TrustedByPairing);
    let mut trusted = open(&fixtures, 1, &presence_intent()).await;

    fixtures
        .trust_view
        .set_standing(key_pair(1).fingerprint(), PeerStanding::Unknown);
    send_from_peer(&mut trusted, &control_record(r#"{"type":"futureMessageType"}"#)).await;

    assert_eq!(
        error_code_of(trusted.script.read_record_until_closed().await),
        Some(ErrorCode::UntrustedPeer)
    );
    assert_eq!(trusted.script.read_record_until_closed().await, None);
}

#[tokio::test(start_paused = true)]
async fn pings_never_extend_the_binding_deadline_of_an_unknown_session() {
    let fixtures = Fixtures::everyone_visible();
    let mut unknown = open(&fixtures, 23, &control_intent_with(None)).await;
    let start = tokio::time::Instant::now();

    for _ in 0..3 {
        tokio::time::advance(Duration::from_secs(3)).await;
        send_from_peer(&mut unknown, &Record::Ping).await;
        assert_eq!(unknown.script.read_record().await, Record::Pong);
    }

    assert_eq!(unknown.script.read_record_until_closed().await, None);
    assert_eq!(start.elapsed(), Duration::from_secs(10));
    assert_eq!(
        next_inbound(&mut unknown).await,
        SessionInbound::Ended(SessionEndReason::BindingDeadlineMissed)
    );
}

#[tokio::test(start_paused = true)]
async fn a_displaced_session_delivers_no_record_that_arrives_after_the_displacement() {
    let fixtures = Fixtures::everyone_visible();
    let peer = key_pair(1).fingerprint();
    fixtures.trust_view.set_standing(peer, PeerStanding::TrustedByPairing);
    let mut older = open(&fixtures, 1, &presence_intent()).await;

    let (_newer, _newer_signal) = fixtures
        .session_registry
        .register(peer, peer, Some(DuplicateKey::Presence))
        .unwrap();
    send_from_peer(
        &mut older,
        &control_record(r#"{"type":"presenceStatus","visibility":"everyone"}"#),
    )
    .await;

    assert_eq!(
        next_inbound(&mut older).await,
        SessionInbound::Ended(SessionEndReason::Superseded)
    );
}

#[tokio::test(start_paused = true)]
async fn an_identity_reset_after_message_two_stops_the_initiator_before_message_three() {
    let fixtures = Fixtures::everyone_visible();
    let (mut device, peer_end) = DuplexEnd::pair();
    let mut script = ScriptedPeer::new(peer_end, &key_pair(2), NoiseRole::Responder);
    let trust_view = Arc::clone(&fixtures.trust_view);
    let initiator = tokio::spawn(async move {
        let outcome = fixtures
            .run_initiator(&mut device, ExpectedPeer::Unverified, control_intent_with(None))
            .await;
        drop(device);
        outcome
    });
    script.end.read_preamble().await;
    script.end.write_bytes(&RESPONDER_ANSWER).await;
    script.read_handshake_message(32..=32).await;

    trust_view.reset_identity();
    let message_two = script.handshake_frame(&[]);
    script.end.write_bytes(&message_two).await;

    assert!(matches!(
        initiator.await.unwrap(),
        Err(SessionError::RefusedLocally(ErrorCode::UntrustedPeer))
    ));
    assert!(script.end.reader.next_frame(&(1..=65_535)).await.is_err());
}

#[tokio::test(start_paused = true)]
async fn the_refusal_of_the_own_key_closes_as_that_of_a_stranger_even_when_the_trust_store_holds_the_key() {
    let fixtures = Fixtures::everyone_visible();
    let own_keys = key_pair(2);
    fixtures
        .trust_view
        .set_standing(own_keys.fingerprint(), PeerStanding::TrustedByPairing);
    let stranger = ClosingStranger::builder()
        .limits(fixtures.connection_limits.clone())
        .build();
    let handshake = ResponderHandshake::builder()
        .local_device_hello(sample_device_hello())
        .trust_view(fixtures.trust_view.clone())
        .connection_limits(fixtures.connection_limits.clone())
        .closing_stranger(stranger.clone())
        .build();
    let (mut device, peer_end) = DuplexEnd::pair();
    let mut peer = ScriptedPeer::new(peer_end, &own_keys, NoiseRole::Initiator);
    let payload = control_intent_with(None).encode().unwrap();
    let script = InitiatorScript::builder().intent_payload(&payload).build();

    let (outcome, ()) = tokio::join!(
        handshake.run(&mut device.reader, &mut device.writer),
        peer.play_initiator(&script)
    );

    assert!(matches!(
        outcome,
        Err(SessionError::RefusedLocally(ErrorCode::UntrustedPeer))
    ));
    assert!(stranger.has_begun());
}
