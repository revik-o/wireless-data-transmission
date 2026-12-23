use std::collections::HashMap;
use std::future::pending;

use serde_json::Value;
use tokio::io::AsyncReadExt;
use tokio::time::Instant;
use wdt_crypto::{LowercaseHex, NoiseRole};

use super::scripted_peer::{
    DuplexEnd, Fixtures, InitiatorScript, RESPONDER_ANSWER, ScriptedPeer, failure_name, framed,
};
use crate::test_support::{DEVICE_HELLO_JSON, hex_to_bytes, key_pair, read_vector_cases, static_key_pair_from_hex};
use crate::{ConnectionIntent, ExpectedPeer, Preamble};

const INTENT_JSON: &[u8] = br#"{"connectionPurpose":"control"}"#;

fn cases_of_kind(kind: &str, expected_count: usize) -> Vec<Value> {
    let cases: Vec<Value> = read_vector_cases("noise/handshake-limits.json")
        .into_iter()
        .filter(|case| case["kind"] == kind)
        .collect();
    assert_eq!(cases.len(), expected_count, "{kind}");
    cases
}

fn text(case: &Value, member: &str) -> String {
    case[member].as_str().unwrap().to_owned()
}

fn number(case: &Value, member: &str) -> u64 {
    case[member].as_u64().unwrap()
}

fn ephemeral_member_of(case: &Value) -> &'static str {
    if is_initiator_reader(case) {
        "initiatorEphemeralPrivateKeyHex"
    } else {
        "responderEphemeralPrivateKeyHex"
    }
}

fn is_initiator_reader(case: &Value) -> bool {
    case["reader"] == "initiator"
}

async fn run_device_after_peer_wrote(case: &Value, fixtures: &Fixtures, device: &mut DuplexEnd) -> String {
    let outcome = if is_initiator_reader(case) {
        fixtures
            .run_initiator(device, ExpectedPeer::Unverified, ConnectionIntent::control())
            .await
    } else {
        fixtures.run_responder(device).await
    };
    failure_name(&outcome)
}

fn assert_outcome(name: &str, expected: &str, observed: &str) {
    assert_eq!(observed, expected, "{name}");
}

#[tokio::test(start_paused = true)]
async fn every_preamble_case_ends_as_the_vector_says() {
    for case in &cases_of_kind("preamble", 23) {
        let name = text(case, "name");
        let fixtures = Fixtures::everyone_visible();
        let (mut device, mut peer) = DuplexEnd::pair();
        peer.write_bytes(&hex_to_bytes(&text(case, "receivedHex"))).await;
        let observed = run_device_after_peer_wrote(case, &fixtures, &mut device).await;
        let is_preamble_failure = ["versionUnsupported", "busy", "preambleInvalid"].contains(&observed.as_str());
        match text(case, "expected").as_str() {
            "valid" => assert!(!is_preamble_failure, "{name}: {observed}"),
            expected => assert_outcome(&name, expected, &observed),
        }
        if !is_initiator_reader(case) {
            drop(device);
            let mut written = Vec::new();
            peer.reader.source_mut().read_to_end(&mut written).await.unwrap();
            let expected_answer = case
                .get("answerHex")
                .map(|answer| hex_to_bytes(answer.as_str().unwrap()));
            assert_eq!(written, expected_answer.unwrap_or_default(), "{name}");
        }
    }
}

#[tokio::test(start_paused = true)]
async fn every_handshake_frame_length_is_checked_from_the_header_before_the_body_is_read() {
    for case in &cases_of_kind("handshakeFrameLength", 13) {
        let name = text(case, "name");
        let length = usize::try_from(number(case, "frameLength")).unwrap();
        let raw_frame = [&u16::try_from(length).unwrap().to_be_bytes()[..], &vec![0; length]].concat();
        let fixtures = Fixtures::everyone_visible();
        let (mut device, peer) = DuplexEnd::pair();
        let mut script = ScriptedPeer::new(peer, &key_pair(1), NoiseRole::Initiator);
        if is_initiator_reader(case) {
            script.end.write_bytes(&RESPONDER_ANSWER).await;
        } else {
            script.end.write_bytes(&Preamble::initiator_bytes()).await;
            if number(case, "messageNumber") == 3 {
                let message_one = script.handshake_frame(&[]);
                script.end.write_bytes(&message_one).await;
            }
        }
        script.end.write_bytes(&raw_frame).await;

        let observed = run_device_after_peer_wrote(case, &fixtures, &mut device).await;

        if text(case, "expected") == "valid" {
            assert_ne!(observed, "handshakeMessageLength", "{name}");
        } else {
            assert_outcome(&name, "handshakeMessageLength", &observed);
            let mut unread_body = vec![0_u8; length];
            device.reader.source_mut().read_exact(&mut unread_body).await.unwrap();
        }
    }
}

#[tokio::test(start_paused = true)]
async fn every_tampered_handshake_message_ends_as_the_vector_says() {
    let cases = cases_of_kind("tamperedMessage", 16);
    let untouched_messages: HashMap<String, String> = cases
        .iter()
        .filter(|case| {
            let name = text(case, "name");
            name.starts_with("message 1 delivered") || name.starts_with("message 2 of 96")
        })
        .map(|case| (text(case, ephemeral_member_of(case)), text(case, "receivedMessageHex")))
        .collect();
    assert_eq!(untouched_messages.len(), 2);
    for case in &cases {
        let name = text(case, "name");
        let fixtures = Fixtures::everyone_visible();
        let (mut device, mut peer) = DuplexEnd::pair();
        let tampered = framed(&hex_to_bytes(&text(case, "receivedMessageHex")));
        let outcome = if is_initiator_reader(case) {
            peer.write_bytes(&RESPONDER_ANSWER).await;
            peer.write_bytes(&tampered).await;
            fixtures
                .run_initiator_with(
                    &mut device,
                    Some(static_key_pair_from_hex(&text(case, "initiatorStaticPrivateKeyHex"))),
                    Some(hex_to_bytes(&text(case, "initiatorEphemeralPrivateKeyHex"))),
                    ExpectedPeer::Unverified,
                    ConnectionIntent::control(),
                )
                .await
        } else {
            peer.write_bytes(&Preamble::initiator_bytes()).await;
            peer.write_bytes(&framed(&hex_to_bytes(&text(case, "receivedMessageOneHex"))))
                .await;
            peer.write_bytes(&tampered).await;
            fixtures
                .run_responder_with(
                    &mut device,
                    Some(static_key_pair_from_hex(&text(case, "responderStaticPrivateKeyHex"))),
                    Some(hex_to_bytes(&text(case, "responderEphemeralPrivateKeyHex"))),
                )
                .await
        };

        assert_outcome(&name, &text(case, "expected"), &failure_name(&outcome));
        if let Some(untouched) = untouched_messages.get(&text(case, ephemeral_member_of(case))) {
            peer.read_preamble().await;
            let written = peer.read_frame(32..=96).await;
            assert_eq!(
                &LowercaseHex::encode(&written),
                untouched,
                "{name}: the device did not use the vector keys"
            );
        }
    }
}

#[tokio::test(start_paused = true)]
async fn a_flipped_byte_of_a_real_message_is_a_decryption_failure_on_the_responder_side() {
    let fixtures = Fixtures::everyone_visible();
    let script = InitiatorScript::builder()
        .intent_payload(INTENT_JSON)
        .flips_message_three(true)
        .build();

    let run = fixtures.run_responder_against_script(&key_pair(1), &script).await;

    assert_eq!(failure_name(&run.outcome), "handshakeDecryptionFailed");
}

#[tokio::test(start_paused = true)]
async fn the_device_hello_protocol_version_must_equal_the_selected_version() {
    for case in &cases_of_kind("deviceHelloVersion", 3) {
        let name = text(case, "name");
        let device_hello_json = text(case, "deviceHelloJson");
        let fixtures = Fixtures::everyone_visible();
        let script = InitiatorScript::builder()
            .intent_payload(INTENT_JSON)
            .device_hello_json(&device_hello_json)
            .build();

        let run = fixtures.run_responder_against_script(&key_pair(1), &script).await;

        assert_outcome(&name, &text(case, "expected"), &failure_name(&run.outcome));
    }
}

fn schedule_of(case: &Value) -> Vec<(String, Vec<u8>, u64, u64)> {
    case["items"]
        .as_array()
        .unwrap()
        .iter()
        .map(|item| {
            (
                text(item, "item"),
                vec![0; usize::try_from(number(item, "byteCount")).unwrap()],
                number(item, "firstByteAtMilliseconds"),
                number(item, "byteIntervalMilliseconds"),
            )
        })
        .collect()
}

async fn play_initiator_schedule(end: DuplexEnd, schedule: Vec<(String, Vec<u8>, u64, u64)>, start: Instant) {
    let mut script = ScriptedPeer::new(end, &key_pair(1), NoiseRole::Initiator);
    for (item, _, first_byte_at, interval) in schedule {
        let bytes = match item.as_str() {
            "preamble" => Preamble::initiator_bytes().to_vec(),
            "message 1 frame" => script.handshake_frame(&[]),
            "message 3 frame" => {
                script.end.read_preamble().await;
                script.read_handshake_message(96..=96).await;
                let frame = script.handshake_frame(INTENT_JSON);
                script.finish_handshake();
                frame
            }
            _ => script.device_hello_frame(DEVICE_HELLO_JSON),
        };
        script
            .end
            .deliver_trickled(&bytes, start, first_byte_at, interval)
            .await;
    }
    pending::<()>().await;
}

async fn play_responder_schedule(end: DuplexEnd, schedule: Vec<(String, Vec<u8>, u64, u64)>, start: Instant) {
    let mut script = ScriptedPeer::new(end, &key_pair(2), NoiseRole::Responder);
    script.end.read_preamble().await;
    for (item, _, first_byte_at, interval) in schedule {
        let bytes = match item.as_str() {
            "preamble answer" => RESPONDER_ANSWER.to_vec(),
            "message 2 frame" => {
                script.read_handshake_message(32..=32).await;
                script.handshake_frame(&[])
            }
            _ => {
                script.read_handshake_message(65..=320).await;
                script.finish_handshake();
                script.device_hello_frame(DEVICE_HELLO_JSON)
            }
        };
        script
            .end
            .deliver_trickled(&bytes, start, first_byte_at, interval)
            .await;
    }
    pending::<()>().await;
}

#[tokio::test(start_paused = true)]
async fn every_deadline_case_fails_at_its_instant_on_the_test_clock() {
    for case in &cases_of_kind("deadline", 19) {
        let name = text(case, "name");
        let fixtures = Fixtures::everyone_visible();
        let (mut device, peer) = DuplexEnd::pair();
        let start = Instant::now();
        let schedule = schedule_of(case);
        let (observed, elapsed) = if is_initiator_reader(case) {
            tokio::select! {
                outcome = fixtures.run_initiator(&mut device, ExpectedPeer::Unverified, ConnectionIntent::control()) => (failure_name(&outcome), start.elapsed()),
                () = play_responder_schedule(peer, schedule, start) => unreachable!(),
            }
        } else {
            tokio::select! {
                outcome = fixtures.run_responder(&mut device) => (failure_name(&outcome), start.elapsed()),
                () = play_initiator_schedule(peer, schedule, start) => unreachable!(),
            }
        };
        match case.get("failsAtMilliseconds") {
            None => assert_outcome(&name, "valid", &observed),
            Some(fails_at) => {
                assert_outcome(&name, "handshakeDeadline", &observed);
                assert_eq!(elapsed.as_millis(), u128::from(fails_at.as_u64().unwrap()), "{name}");
            }
        }
    }
}
