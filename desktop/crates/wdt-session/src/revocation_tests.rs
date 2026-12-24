use std::time::Duration;

use futures::{FutureExt, StreamExt};
use tokio::time::{sleep, timeout};
use wdt_crypto::NoiseRole;
use wdt_protocol::{ErrorCode, Record};

use crate::conformance_tests::scripted_peer::{DuplexEnd, EVENT_LIMIT, Fixtures, RESPONDER_ANSWER, ScriptedPeer};
use crate::session_harness::*;
use crate::test_support::{DEVICE_HELLO_JSON, key_pair};
use crate::{
    ConnectionIntent, EstablishedHandshake, ExpectedPeer, PeerStanding, SessionEndReason, SessionError, SessionInbound,
};

const REVOCATIONS_BEYOND_THE_BROADCAST_CAPACITY: std::ops::Range<u8> = 20..29;

fn untrusted() -> SessionEndReason {
    SessionEndReason::RefusedLocally(ErrorCode::UntrustedPeer)
}

async fn open_unknown_session_with_an_offer(fixtures: &Fixtures) -> Session {
    let mut session = open(fixtures, &ConnectionIntent::control()).await;
    send(&mut session, &control_record(OFFER)).await;
    settle().await;
    session
}

fn take_without_letting_the_reader_run(session: &mut Session) -> Vec<SessionInbound> {
    let mut taken = Vec::new();
    while let Some(Some(item)) = session.inbound.next().now_or_never() {
        taken.push(item);
    }
    taken
}

#[tokio::test(start_paused = true)]
async fn removing_a_device_trusted_during_the_session_hands_out_none_of_its_queued_records() {
    let fixtures = Fixtures::everyone_visible();
    let mut session = open_unknown_session_with_an_offer(&fixtures).await;
    fixtures.trust_view.set_standing(peer(), PeerStanding::TrustedFromOffer);
    send_numbered(&mut session, 0..5).await;

    fixtures.trust_view.remove_device(peer());
    let taken = take_without_letting_the_reader_run(&mut session);

    assert_eq!(taken, Vec::new());
    assert_eq!(drain_to_end(&mut session.inbound).await, (Vec::new(), untrusted()));
}

async fn lose_the_revocation_behind_other_removals(queued: usize) {
    let fixtures = Fixtures::everyone_visible();
    let mut session = open_unknown_session_with_an_offer(&fixtures).await;
    fixtures.trust_view.set_standing(peer(), PeerStanding::TrustedFromOffer);
    send_numbered(&mut session, 0..queued).await;

    fixtures.trust_view.remove_device(peer());
    for seed in REVOCATIONS_BEYOND_THE_BROADCAST_CAPACITY {
        fixtures.trust_view.remove_device(key_pair(seed).fingerprint());
    }
    settle().await;

    assert!(!is_registered(&fixtures), "still open with {queued} queued records");
    assert_eq!(drain_to_end(&mut session.inbound).await, (Vec::new(), untrusted()));
}

#[tokio::test(start_paused = true)]
async fn a_lagged_revocation_of_a_device_trusted_during_the_session_ends_the_waiting_session() {
    lose_the_revocation_behind_other_removals(0).await;
}

#[tokio::test(start_paused = true)]
async fn a_lagged_revocation_of_a_device_trusted_during_the_session_ends_the_blocked_session() {
    lose_the_revocation_behind_other_removals(MORE_THAN_THE_QUEUE).await;
}

#[tokio::test(start_paused = true)]
async fn trusting_a_removed_device_again_does_not_keep_its_session() {
    let fixtures = trusting_fixtures();
    let mut session = open(&fixtures, &presence_intent()).await;
    send_numbered(&mut session, 0..5).await;

    fixtures.trust_view.remove_device(peer());
    fixtures.trust_view.set_standing(peer(), PeerStanding::TrustedByPairing);
    let taken = take_without_letting_the_reader_run(&mut session);
    settle().await;

    assert_eq!(taken, Vec::new());
    assert!(!is_registered(&fixtures));
    assert_eq!(drain_to_end(&mut session.inbound).await, (Vec::new(), untrusted()));
}

#[tokio::test(start_paused = true)]
async fn a_trust_change_outranks_a_local_close() {
    let fixtures = trusting_fixtures();
    let mut session = open(&fixtures, &presence_intent()).await;
    settle().await;

    fixtures.trust_view.set_standing(peer(), PeerStanding::Unknown);
    session.connection.close();

    assert_eq!(drain_to_end(&mut session.inbound).await, (Vec::new(), untrusted()));
    let written = records_until_closed(&mut session).await;
    assert_eq!(error_code_of(written.last()), Some(ErrorCode::UntrustedPeer));
}

#[tokio::test(start_paused = true)]
async fn the_untrusted_peer_error_goes_ahead_of_the_records_in_the_writer_queue() {
    let fixtures = trusting_fixtures();
    let mut session = open_over(
        &fixtures,
        DuplexEnd::pair_with_capacity(SMALL_SOCKET_BYTES),
        &presence_intent(),
    )
    .await;
    fill_the_writer_queue(&session).await;

    fixtures.trust_view.remove_device(peer());
    sleep(Duration::from_secs(1)).await;
    let written = records_until_closed(&mut session).await;

    assert_eq!(error_code_of(written.last()), Some(ErrorCode::UntrustedPeer));
    let pongs = written.iter().filter(|record| **record == Record::Pong).count();
    assert!(pongs < QUEUE_CAPACITY / 2, "{pongs} queued records went out first");
}

#[tokio::test(start_paused = true)]
async fn a_device_that_was_removed_before_the_handshake_keeps_its_new_session() {
    let fixtures = Fixtures::everyone_visible();
    fixtures.trust_view.remove_device(peer());
    fixtures.trust_view.set_standing(peer(), PeerStanding::TrustedByPairing);
    let mut session = open(&fixtures, &presence_intent()).await;

    send_numbered(&mut session, 0..1).await;

    assert!(is_registered(&fixtures));
    assert_eq!(number_of(&next_item(&mut session.inbound).await.unwrap()), Some(0));

    let trusted = trusting_fixtures();
    trusted.trust_view.remove_device(key_pair(2).fingerprint());
    trusted
        .trust_view
        .set_standing(key_pair(2).fingerprint(), PeerStanding::TrustedByPairing);
    let mut outgoing = open_initiator(&trusted, presence_intent()).await;
    send_numbered(&mut outgoing, 0..1).await;

    assert_eq!(number_of(&next_item(&mut outgoing.inbound).await.unwrap()), Some(0));
}

async fn connect_out_while_the_trust_changes(
    fixtures: &Fixtures,
    intent: ConnectionIntent,
    before_message_two: impl FnOnce(),
    before_device_hello: impl FnOnce(),
) -> (Result<EstablishedHandshake, SessionError>, DuplexEnd, ScriptedPeer) {
    let (mut device, peer_end) = DuplexEnd::pair();
    let mut script = ScriptedPeer::new(peer_end, &key_pair(2), NoiseRole::Responder);
    let expected_peer = ExpectedPeer::Fingerprint(key_pair(2).fingerprint());
    let answering = async {
        script.end.read_preamble().await;
        script.end.write_bytes(&RESPONDER_ANSWER).await;
        script.read_handshake_message(32..=32).await;
        before_message_two();
        let message_two = script.handshake_frame(&[]);
        script.end.write_bytes(&message_two).await;
        if timeout(Duration::from_secs(1), script.read_handshake_message(65..=320))
            .await
            .is_ok()
        {
            script.finish_handshake();
            before_device_hello();
            let device_hello = script.device_hello_frame(DEVICE_HELLO_JSON);
            script.end.write_bytes(&device_hello).await;
        }
    };
    let (outcome, ()) = timeout(EVENT_LIMIT, async {
        tokio::join!(fixtures.run_initiator(&mut device, expected_peer, intent), answering)
    })
    .await
    .expect("the handshake did not end");
    (outcome, device, script)
}

fn fixtures_trusting_the_called_peer() -> Fixtures {
    let fixtures = Fixtures::everyone_visible();
    fixtures
        .trust_view
        .set_standing(key_pair(2).fingerprint(), PeerStanding::TrustedByPairing);
    fixtures
}

fn remove_the_called_peer_behind_other_removals(fixtures: &Fixtures) {
    fixtures.trust_view.remove_device(key_pair(2).fingerprint());
    for seed in REVOCATIONS_BEYOND_THE_BROADCAST_CAPACITY {
        fixtures.trust_view.remove_device(key_pair(seed).fingerprint());
    }
}

fn is_refused_as_untrusted(outcome: &Result<EstablishedHandshake, SessionError>) -> bool {
    matches!(outcome, Err(SessionError::RefusedLocally(ErrorCode::UntrustedPeer)))
}

#[tokio::test(start_paused = true)]
async fn a_peer_removed_during_the_outgoing_handshake_gets_no_session() {
    let fixtures = fixtures_trusting_the_called_peer();

    let (outcome, _device, _script) = connect_out_while_the_trust_changes(
        &fixtures,
        presence_intent(),
        || fixtures.trust_view.remove_device(key_pair(2).fingerprint()),
        || {},
    )
    .await;

    assert!(is_refused_as_untrusted(&outcome));
}

#[tokio::test(start_paused = true)]
async fn a_lagged_removal_during_the_outgoing_handshake_gets_no_session() {
    let fixtures = fixtures_trusting_the_called_peer();

    let (outcome, _device, _script) = connect_out_while_the_trust_changes(
        &fixtures,
        presence_intent(),
        || remove_the_called_peer_behind_other_removals(&fixtures),
        || {},
    )
    .await;

    assert!(is_refused_as_untrusted(&outcome));
}

async fn assert_a_change_after_the_second_message_ends_the_session(change: impl Fn(&Fixtures)) {
    let fixtures = fixtures_trusting_the_called_peer();

    let (outcome, device, _script) =
        connect_out_while_the_trust_changes(&fixtures, presence_intent(), || {}, || change(&fixtures)).await;
    let mut connection = fixtures.start_connection(outcome.unwrap(), device);
    let mut inbound = connection.subscribe().unwrap();

    assert_eq!(drain_to_end(&mut inbound).await, (Vec::new(), untrusted()));
}

#[tokio::test(start_paused = true)]
async fn a_lagged_removal_after_the_second_message_ends_the_outgoing_session() {
    assert_a_change_after_the_second_message_ends_the_session(remove_the_called_peer_behind_other_removals).await;
}

#[tokio::test(start_paused = true)]
async fn a_peer_removed_and_trusted_again_after_the_second_message_loses_the_outgoing_session() {
    assert_a_change_after_the_second_message_ends_the_session(|fixtures| {
        remove_the_called_peer_behind_other_removals(fixtures);
        fixtures
            .trust_view
            .set_standing(key_pair(2).fingerprint(), PeerStanding::TrustedByPairing);
    })
    .await;
}

#[tokio::test(start_paused = true)]
async fn a_pairing_session_to_an_unknown_peer_opens_while_another_device_is_removed() {
    let fixtures = Fixtures::everyone_visible();
    fixtures.trust_view.remove_device(key_pair(2).fingerprint());

    let (outcome, device, _script) = connect_out_while_the_trust_changes(
        &fixtures,
        ConnectionIntent::control(),
        || fixtures.trust_view.remove_device(peer()),
        || {},
    )
    .await;
    let _connection = fixtures.start_connection(outcome.unwrap(), device);
    settle().await;

    assert_eq!(fixtures.session_registry.session_count(&key_pair(2).fingerprint()), 1);
}
