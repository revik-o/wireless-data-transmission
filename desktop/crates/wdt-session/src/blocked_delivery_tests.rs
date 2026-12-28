use std::time::Duration;

use futures::{FutureExt, StreamExt};
use tokio::time::{Instant, sleep};
use wdt_crypto::DeviceFingerprint;
use wdt_protocol::{ControlMessage, ErrorCode, PairingFailureReason, PairingResult, Record};

use crate::conformance_tests::scripted_peer::{DuplexEnd, Fixtures};
use crate::session_harness::*;
use crate::test_support::key_pair;
use crate::{
    ConnectionIntent, DuplicateKey, PeerStanding, SessionActivity, SessionEndReason, SessionInbound, TransportFailure,
};

async fn assert_request_then_numbered_records(session: &mut Session) {
    let (records, reason) = drain_to_end(&mut session.inbound).await;
    assert!(matches!(
        records.first(),
        Some(SessionInbound::Message(ControlMessage::PairingRequest(_)))
    ));
    assert_eq!(
        numbers_of(&records),
        (0..STRANGER_QUEUE_CAPACITY - 1).collect::<Vec<_>>()
    );
    assert_eq!(reason, SessionEndReason::PairingFinished);
}

#[tokio::test(start_paused = true)]
async fn a_full_queue_is_backpressure_and_every_record_arrives_in_order_while_the_own_pings_go_on() {
    let fixtures = trusting_fixtures();
    let mut session = open(&fixtures, &presence_intent()).await;
    let start = Instant::now();
    send_numbered(&mut session, 0..MORE_THAN_THE_QUEUE).await;
    send(&mut session, &Record::Ping).await;
    let mut sent = MORE_THAN_THE_QUEUE;

    for interval in 1..=8 {
        assert_eq!(next_sent_record(&mut session).await, Record::Ping);
        assert_eq!(start.elapsed().as_secs(), interval * 30);
        send_numbered(&mut session, sent..=sent).await;
        sent += 1;
    }
    assert!(is_registered(&fixtures));

    let mut records = Vec::new();
    for _ in 0..sent {
        records.push(next_item(&mut session.inbound).await.unwrap());
    }
    assert_eq!(numbers_of(&records), (0..sent).collect::<Vec<_>>());
    settle().await;
    assert_eq!(session.script.read_buffered_record().await, Some(Record::Pong));
    assert_eq!(session.script.read_buffered_record().await, None);
    assert!(session.inbound.next().now_or_never().is_none());
    assert!(is_registered(&fixtures));
}

#[tokio::test(start_paused = true)]
async fn the_silence_timeout_does_not_run_while_blocked_and_starts_anew_when_the_queue_takes_the_record() {
    let fixtures = trusting_fixtures();
    let mut session = open(&fixtures, &presence_intent()).await;
    send_numbered(&mut session, 0..=QUEUE_CAPACITY).await;

    sleep(Duration::from_secs(300)).await;
    assert!(is_registered(&fixtures));
    let taken = next_item(&mut session.inbound).await.unwrap();
    let taken_at = Instant::now();

    assert_open_until(&fixtures, taken_at, Duration::from_secs(120)).await;
    let (records, reason) = drain_to_end(&mut session.inbound).await;
    assert_eq!(number_of(&taken), Some(0));
    assert_eq!(numbers_of(&records), (1..=QUEUE_CAPACITY).collect::<Vec<_>>());
    assert_eq!(reason, SessionEndReason::Failed(TransportFailure::SilenceTimeout));
}

#[tokio::test(start_paused = true)]
async fn an_event_that_does_not_end_the_session_loses_and_repeats_no_record() {
    let fixtures = trusting_fixtures();
    let mut session = open(&fixtures, &presence_intent()).await;
    send_numbered(&mut session, 0..MORE_THAN_THE_QUEUE).await;

    for _ in 0..3 {
        fixtures.trust_view.remove_device(key_pair(7).fingerprint());
        session.connection.set_activity(SessionActivity::Transferring);
        settle().await;
    }
    for _ in 0..20 {
        fixtures.trust_view.remove_device(key_pair(7).fingerprint());
    }
    settle().await;

    let mut records = Vec::new();
    for _ in 0..MORE_THAN_THE_QUEUE {
        records.push(next_item(&mut session.inbound).await.unwrap());
    }
    assert_eq!(numbers_of(&records), (0..MORE_THAN_THE_QUEUE).collect::<Vec<_>>());
    assert!(session.inbound.next().now_or_never().is_none());
    assert_open_until(&fixtures, Instant::now(), Duration::from_secs(60)).await;
}

#[tokio::test(start_paused = true)]
async fn removing_the_peer_ends_a_blocked_session_at_once_and_drops_every_queued_record() {
    let fixtures = trusting_fixtures();
    let mut session = open(&fixtures, &presence_intent()).await;
    send_numbered(&mut session, 0..MORE_THAN_THE_QUEUE).await;

    fixtures.trust_view.remove_device(peer());
    settle().await;

    assert!(!is_registered(&fixtures));
    let written = records_until_closed(&mut session).await;
    assert_eq!(error_code_of(written.last()), Some(ErrorCode::UntrustedPeer));
    assert_eq!(
        drain_to_end(&mut session.inbound).await,
        (Vec::new(), SessionEndReason::RefusedLocally(ErrorCode::UntrustedPeer))
    );
}

#[tokio::test(start_paused = true)]
async fn an_identity_reset_ends_a_blocked_session_of_an_unknown_device_and_drops_its_queued_records() {
    let fixtures = Fixtures::everyone_visible();
    let mut session = open(&fixtures, &ConnectionIntent::control()).await;
    send_numbered(&mut session, 0..MORE_THAN_THE_QUEUE).await;

    fixtures.trust_view.reset_identity();
    settle().await;

    assert!(!is_registered(&fixtures));
    assert_eq!(
        drain_to_end(&mut session.inbound).await,
        (Vec::new(), SessionEndReason::RefusedLocally(ErrorCode::UntrustedPeer))
    );
}

#[tokio::test(start_paused = true)]
async fn a_revocation_drops_the_queued_records_even_when_the_standing_of_the_peer_did_not_change() {
    let fixtures = Fixtures::everyone_visible();
    let mut session = open(&fixtures, &ConnectionIntent::control()).await;
    send_numbered(&mut session, 0..MORE_THAN_THE_QUEUE).await;

    fixtures.trust_view.remove_device(peer());
    settle().await;

    assert!(!is_registered(&fixtures));
    assert_eq!(
        drain_to_end(&mut session.inbound).await,
        (Vec::new(), SessionEndReason::RefusedLocally(ErrorCode::UntrustedPeer))
    );
}

#[tokio::test(start_paused = true)]
async fn a_lost_standing_is_seen_before_a_queued_or_waiting_record_is_handed_out() {
    let fixtures = trusting_fixtures();
    let mut session = open(&fixtures, &presence_intent()).await;
    send_numbered(&mut session, 0..=QUEUE_CAPACITY).await;

    fixtures.trust_view.set_standing(peer(), PeerStanding::Unknown);

    assert_eq!(
        drain_to_end(&mut session.inbound).await,
        (Vec::new(), SessionEndReason::RefusedLocally(ErrorCode::UntrustedPeer))
    );
}

#[tokio::test(start_paused = true)]
async fn a_newer_session_ends_a_blocked_one_whose_queued_records_are_never_handed_out() {
    let fixtures = trusting_fixtures();
    let mut older = open(&fixtures, &presence_intent()).await;
    send_numbered(&mut older, 0..MORE_THAN_THE_QUEUE).await;

    let _newer = open(&fixtures, &presence_intent()).await;

    settle().await;
    assert_eq!(records_until_closed(&mut older).await, Vec::new());
    assert_eq!(
        drain_to_end(&mut older.inbound).await,
        (Vec::new(), SessionEndReason::Superseded)
    );
}

#[tokio::test(start_paused = true)]
async fn a_duplicate_from_the_other_side_ends_a_blocked_session_with_duplicate_session() {
    let fixtures = trusting_fixtures();
    let mut session = open(&fixtures, &presence_intent()).await;
    send_numbered(&mut session, 0..MORE_THAN_THE_QUEUE).await;
    let smaller_initiator = (0..=u8::MAX)
        .map(|seed| DeviceFingerprint::of_public_key(&[seed; 32]))
        .find(|fingerprint| fingerprint.as_bytes() < peer().as_bytes())
        .unwrap();

    let _survivor = fixtures
        .session_registry
        .register(peer(), smaller_initiator, Some(DuplicateKey::Presence))
        .unwrap();

    settle().await;
    let written = records_until_closed(&mut session).await;
    assert_eq!(error_code_of(written.last()), Some(ErrorCode::DuplicateSession));
    assert_eq!(
        drain_to_end(&mut session.inbound).await,
        (
            Vec::new(),
            SessionEndReason::RefusedLocally(ErrorCode::DuplicateSession)
        )
    );
}

#[tokio::test(start_paused = true)]
async fn closing_a_blocked_session_ends_the_session_at_once_and_drops_its_queued_records() {
    let fixtures = trusting_fixtures();
    let mut session = open(&fixtures, &presence_intent()).await;
    send_numbered(&mut session, 0..MORE_THAN_THE_QUEUE).await;

    session.connection.close_gracefully();

    settle().await;
    assert!(!is_registered(&fixtures));
    assert_eq!(records_until_closed(&mut session).await, Vec::new());
    assert_eq!(
        drain_to_end(&mut session.inbound).await,
        (Vec::new(), SessionEndReason::ClosedLocally)
    );
}

#[tokio::test(start_paused = true)]
async fn dropping_the_connection_closes_a_blocked_session_at_once_and_keeps_the_queued_records() {
    let fixtures = trusting_fixtures();
    let mut session = open(&fixtures, &presence_intent()).await;
    send_numbered(&mut session, 0..MORE_THAN_THE_QUEUE).await;

    drop(session.connection);
    settle().await;

    assert!(!is_registered(&fixtures));
    let (records, reason) = drain_to_end(&mut session.inbound).await;
    assert_eq!(numbers_of(&records), (0..QUEUE_CAPACITY).collect::<Vec<_>>());
    assert_eq!(reason, SessionEndReason::ClosedLocally);
}

#[tokio::test(start_paused = true)]
async fn records_read_before_the_peer_closed_are_processed_even_after_the_connection_is_dropped() {
    let fixtures = trusting_fixtures();
    let mut session = open(&fixtures, &presence_intent()).await;
    send_numbered(&mut session, 0..3).await;
    close_from_the_peer(&mut session).await;
    settle().await;
    assert!(!is_registered(&fixtures));

    drop(session.connection);

    let (records, reason) = drain_to_end(&mut session.inbound).await;
    assert_eq!(numbers_of(&records), [0, 1, 2]);
    assert_eq!(reason, SessionEndReason::PeerClosed);
}

#[tokio::test(start_paused = true)]
async fn dropping_the_inbound_stream_of_a_blocked_session_closes_the_session_at_once() {
    let fixtures = trusting_fixtures();
    let mut session = open(&fixtures, &presence_intent()).await;
    send_numbered(&mut session, 0..=QUEUE_CAPACITY).await;

    drop(session.inbound);
    settle().await;

    assert!(!is_registered(&fixtures));
}

#[tokio::test(start_paused = true)]
async fn closing_a_session_that_waits_for_a_frame_reports_a_local_close() {
    let fixtures = trusting_fixtures();
    let mut session = open(&fixtures, &presence_intent()).await;
    settle().await;

    session.connection.close_gracefully();
    settle().await;

    assert!(!is_registered(&fixtures));
    assert_eq!(
        drain_to_end(&mut session.inbound).await,
        (Vec::new(), SessionEndReason::ClosedLocally)
    );
}

#[tokio::test(start_paused = true)]
async fn closing_a_session_whose_writer_queue_is_full_still_shuts_down_gracefully() {
    let fixtures = trusting_fixtures();
    let mut session = open_over(&fixtures, DuplexEnd::pair_with_capacity(512), &presence_intent()).await;
    fill_the_writer_queue(&session).await;

    session.connection.close_gracefully();
    settle().await;
    let closed_at = Instant::now();
    records_until_closed(&mut session).await;

    assert!(closed_at.elapsed() < Duration::from_secs(1));
}

#[tokio::test(start_paused = true)]
async fn the_binding_deadline_closes_a_blocked_session_of_an_unknown_device_at_ten_seconds() {
    let fixtures = Fixtures::everyone_visible();
    let mut session = open(&fixtures, &ConnectionIntent::control()).await;
    let start = Instant::now();
    send_numbered(&mut session, 0..MORE_THAN_THE_QUEUE).await;

    assert_open_until(&fixtures, start, Duration::from_secs(10)).await;

    let (records, reason) = drain_to_end(&mut session.inbound).await;
    assert_eq!(numbers_of(&records), (0..STRANGER_QUEUE_CAPACITY).collect::<Vec<_>>());
    assert_eq!(reason, SessionEndReason::BindingDeadlineMissed);
}

#[tokio::test(start_paused = true)]
async fn the_pairing_timer_closes_a_blocked_session_after_120_seconds() {
    let fixtures = Fixtures::everyone_visible();
    sleep(Duration::from_secs(5)).await;
    let start = Instant::now();
    let mut session = open_blocked_pairing(&fixtures).await;

    assert_open_until(&fixtures, start, Duration::from_secs(120)).await;

    assert_request_then_numbered_records(&mut session).await;
}

#[tokio::test(start_paused = true)]
async fn the_end_of_the_pairing_attempt_closes_a_blocked_session_at_once() {
    let fixtures = Fixtures::everyone_visible();
    let mut session = open_blocked_pairing(&fixtures).await;
    let cancelled = ControlMessage::PairingResult(PairingResult {
        trusted: false,
        failure_reason: Some(PairingFailureReason::Cancelled),
    });

    send_message(&session, &cancelled).await.unwrap();
    settle().await;

    assert!(!is_registered(&fixtures));
    let written = records_until_closed(&mut session).await;
    assert_eq!(
        written,
        [control_record(
            r#"{"type":"pairingResult","trusted":false,"failureReason":"cancelled"}"#
        )]
    );
    assert_request_then_numbered_records(&mut session).await;
}

#[tokio::test(start_paused = true)]
async fn a_write_stall_of_the_own_writer_closes_a_blocked_session_after_60_seconds() {
    let fixtures = trusting_fixtures();
    let mut session = open_over(&fixtures, DuplexEnd::pair_with_capacity(16_384), &presence_intent()).await;
    send_numbered(&mut session, 0..MORE_THAN_THE_QUEUE).await;
    let too_large_for_the_socket = segment_of(40_000);
    let start = Instant::now();

    send_record(&session, too_large_for_the_socket).await.unwrap();

    assert_open_until(&fixtures, start, Duration::from_secs(60)).await;
    let (records, reason) = drain_to_end(&mut session.inbound).await;
    assert_eq!(numbers_of(&records), (0..QUEUE_CAPACITY).collect::<Vec<_>>());
    assert_eq!(reason, SessionEndReason::Failed(TransportFailure::WriteStall));
}

#[tokio::test(start_paused = true)]
async fn a_message_that_cannot_be_encoded_is_refused_locally_and_the_session_goes_on() {
    let fixtures = trusting_fixtures();
    let mut session = open(&fixtures, &presence_intent()).await;
    let broken = ControlMessage::PairingResult(PairingResult {
        trusted: true,
        failure_reason: Some(PairingFailureReason::Busy),
    });

    let refused = send_message(&session, &broken).await;
    send_record(&session, Record::Pong).await.unwrap();

    assert!(matches!(refused, Err(crate::SessionError::EncodingFailed)));
    assert_eq!(next_sent_record(&mut session).await, Record::Pong);
    settle().await;
    assert!(is_registered(&fixtures));
}

#[tokio::test(start_paused = true)]
async fn the_queue_blocks_after_16_records_of_a_stranger_and_64_of_a_trusted_device_and_loses_none() {
    for (is_trusted, capacity) in [(false, STRANGER_QUEUE_CAPACITY), (true, QUEUE_CAPACITY)] {
        let fixtures = if is_trusted {
            trusting_fixtures()
        } else {
            Fixtures::everyone_visible()
        };
        let mut session = open(&fixtures, &ConnectionIntent::control()).await;
        send(&mut session, &control_record(OFFER)).await;
        send_numbered(&mut session, 0..capacity - 1).await;
        send(&mut session, &Record::Ping).await;
        settle().await;
        assert_eq!(session.script.read_buffered_record().await, Some(Record::Pong));

        send_numbered(&mut session, [capacity - 1]).await;
        send(&mut session, &Record::Ping).await;
        settle().await;
        assert_eq!(session.script.read_buffered_record().await, None, "capacity {capacity}");

        sleep(Duration::from_secs(301)).await;
        assert!(is_registered(&fixtures));
        for _ in 0..10 {
            assert_eq!(next_sent_record(&mut session).await, Record::Ping);
        }
        let first = next_item(&mut session.inbound).await.unwrap();
        let taken_at = Instant::now();
        settle().await;
        assert!(matches!(
            first,
            SessionInbound::Message(ControlMessage::TransferOffer(_))
        ));
        assert_eq!(session.script.read_buffered_record().await, Some(Record::Pong));
        assert_open_until(&fixtures, taken_at, Duration::from_secs(120)).await;
        let (records, reason) = drain_to_end(&mut session.inbound).await;
        assert_eq!(numbers_of(&records), (0..capacity).collect::<Vec<_>>());
        assert_eq!(reason, SessionEndReason::Failed(TransportFailure::SilenceTimeout));
    }
}
