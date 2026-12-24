use std::time::Duration;

use futures::{FutureExt, StreamExt};
use tokio::io::AsyncWriteExt;
use tokio::runtime::Handle;
use tokio::time::{Instant, advance, sleep, timeout};
use wdt_protocol::{ControlMessage, ErrorCode, PairingFailureReason, PairingResult, Record};

use crate::conformance_tests::scripted_peer::{DuplexEnd, Fixtures};
use crate::session_harness::*;
use crate::{ConnectionIntent, SessionActivity, SessionEndReason, SessionInbound, TransportFailure};

const WRITE_STALL_SOCKET_BYTES: usize = 16_384;
const TOO_LARGE_FOR_THE_SOCKET: usize = 40_000;
const BUFFERED_RECORDS: usize = 40;
const LARGER_THAN_THE_SMALL_SOCKET: usize = 600;

fn write_stall() -> SessionEndReason {
    SessionEndReason::Failed(TransportFailure::WriteStall)
}

fn pairing_result(trusted: bool) -> ControlMessage {
    ControlMessage::PairingResult(PairingResult {
        trusted,
        failure_reason: (!trusted).then_some(PairingFailureReason::Cancelled),
    })
}

fn final_result_record() -> Record {
    control_record(r#"{"type":"pairingResult","trusted":true}"#)
}

async fn open_with_a_stalling_writer(fixtures: &Fixtures) -> Session {
    let session = open_over(
        fixtures,
        DuplexEnd::pair_with_capacity(WRITE_STALL_SOCKET_BYTES),
        &presence_intent(),
    )
    .await;
    send_record(&session, segment_of(TOO_LARGE_FOR_THE_SOCKET))
        .await
        .unwrap();
    session
}

fn alive_tasks() -> usize {
    Handle::current().metrics().num_alive_tasks()
}

#[tokio::test(start_paused = true)]
async fn a_due_binding_deadline_is_noticed_before_any_further_frame() {
    let fixtures = Fixtures::everyone_visible();
    let mut session = open(&fixtures, &ConnectionIntent::control()).await;
    settle().await;

    send_at_once(&mut session, (0..BUFFERED_RECORDS).map(numbered_record)).await;
    advance(Duration::from_secs(11)).await;

    let (records, reason) = drain_to_end(&mut session.inbound).await;
    assert_eq!(numbers_of(&records), Vec::<usize>::new());
    assert_eq!(reason, SessionEndReason::BindingDeadlineMissed);
}

#[tokio::test(start_paused = true)]
async fn a_message_that_would_bind_the_session_after_the_binding_deadline_binds_nothing() {
    let fixtures = Fixtures::everyone_visible();
    let mut session = open(&fixtures, &ConnectionIntent::control()).await;
    settle().await;

    send_at_once(&mut session, [control_record(OFFER)]).await;
    advance(Duration::from_secs(11)).await;

    assert_eq!(
        drain_to_end(&mut session.inbound).await,
        (Vec::new(), SessionEndReason::BindingDeadlineMissed)
    );
}

#[tokio::test(start_paused = true)]
async fn a_record_that_gets_room_after_the_binding_deadline_is_dropped() {
    let fixtures = Fixtures::everyone_visible();
    let mut session = open(&fixtures, &ConnectionIntent::control()).await;
    send_numbered(&mut session, 0..MORE_THAN_THE_QUEUE).await;

    let first = session.inbound.next().now_or_never().flatten().unwrap();
    advance(Duration::from_secs(11)).await;

    let (records, reason) = drain_to_end(&mut session.inbound).await;
    assert_eq!(number_of(&first), Some(0));
    assert_eq!(numbers_of(&records), (1..QUEUE_CAPACITY).collect::<Vec<_>>());
    assert_eq!(reason, SessionEndReason::BindingDeadlineMissed);
}

#[tokio::test(start_paused = true)]
async fn the_end_of_the_pairing_attempt_is_noticed_before_any_further_frame() {
    let fixtures = Fixtures::everyone_visible();
    let mut session = open_token_session(&fixtures).await;
    settle().await;

    send_at_once(&mut session, (0..BUFFERED_RECORDS).map(numbered_record)).await;
    send_message(&session, &pairing_result(false)).await.unwrap();

    let (records, reason) = drain_to_end(&mut session.inbound).await;
    assert_eq!(numbers_of(&records), Vec::<usize>::new());
    assert_eq!(reason, SessionEndReason::PairingFinished);
}

#[tokio::test(start_paused = true)]
async fn records_sent_before_the_peer_closed_arrive_although_a_deadline_is_running() {
    let fixtures = Fixtures::everyone_visible();
    let mut session = open(&fixtures, &ConnectionIntent::control()).await;

    send_at_once(&mut session, (0..3).map(numbered_record)).await;
    close_from_the_peer(&mut session).await;

    let (records, reason) = drain_to_end(&mut session.inbound).await;
    assert_eq!(numbers_of(&records), [0, 1, 2]);
    assert_eq!(reason, SessionEndReason::PeerClosed);
}

#[tokio::test(start_paused = true)]
async fn a_dead_writer_ends_the_session_five_seconds_later_although_the_peer_goes_on() {
    let fixtures = trusting_fixtures();
    let mut session = open_with_a_stalling_writer(&fixtures).await;
    let start = Instant::now();

    for _ in 0..64 {
        sleep(Duration::from_secs(1)).await;
        send(&mut session, &Record::Ping).await;
    }

    assert_open_until(&fixtures, start, Duration::from_secs(65)).await;
    assert_eq!(drain_to_end(&mut session.inbound).await, (Vec::new(), write_stall()));
}

#[tokio::test(start_paused = true)]
async fn the_time_to_read_on_after_a_writer_failure_ends_before_any_further_frame() {
    let fixtures = trusting_fixtures();
    let mut session = open_with_a_stalling_writer(&fixtures).await;
    sleep(Duration::from_secs(61)).await;

    send_at_once(&mut session, (0..BUFFERED_RECORDS).map(numbered_record)).await;
    advance(Duration::from_secs(5)).await;

    let (records, reason) = drain_to_end(&mut session.inbound).await;
    assert_eq!(numbers_of(&records), Vec::<usize>::new());
    assert_eq!(reason, write_stall());
}

#[tokio::test(start_paused = true)]
async fn the_last_records_of_the_peer_arrive_after_a_writer_failure() {
    let fixtures = trusting_fixtures();
    let mut session = open_with_a_stalling_writer(&fixtures).await;
    sleep(Duration::from_secs(62)).await;

    let unsupported = control_record(r#"{"type":"somethingNewer"}"#);
    send_at_once(&mut session, [Record::Ping, unsupported]).await;
    send_numbered(&mut session, 0..3).await;
    close_from_the_peer(&mut session).await;

    let (records, reason) = drain_to_end(&mut session.inbound).await;
    assert_eq!(numbers_of(&records), [0, 1, 2]);
    assert_eq!(reason, SessionEndReason::PeerClosed);
}

#[tokio::test(start_paused = true)]
async fn pings_alone_keep_a_session_open_and_silence_after_the_last_one_ends_the_session() {
    let fixtures = trusting_fixtures();
    let mut session = open(&fixtures, &presence_intent()).await;

    for _ in 0..5 {
        sleep(Duration::from_secs(90)).await;
        send(&mut session, &Record::Ping).await;
    }
    settle().await;
    let last_ping_at = Instant::now() - Duration::from_millis(1);

    assert!(is_registered(&fixtures));
    assert_open_until(&fixtures, last_ping_at, Duration::from_secs(120)).await;
}

#[tokio::test(start_paused = true)]
async fn a_change_of_activity_does_not_restart_the_silence_timeout() {
    for (activity, changed_after, ends_after) in [
        (SessionActivity::Transferring, 50, 60),
        (SessionActivity::Idle, 100, 120),
    ] {
        let fixtures = trusting_fixtures();
        let session = open(&fixtures, &presence_intent()).await;
        let start = Instant::now();

        sleep(Duration::from_secs(changed_after)).await;
        session.connection.set_activity(activity);

        assert_open_until(&fixtures, start, Duration::from_secs(ends_after)).await;
    }
}

#[tokio::test(start_paused = true)]
async fn a_record_for_a_dropped_inbound_stream_ends_the_session() {
    let fixtures = trusting_fixtures();
    let mut session = open(&fixtures, &presence_intent()).await;
    drop(session.inbound);
    settle().await;
    assert!(is_registered(&fixtures));

    let frame = session.script.seal_frame(&numbered_record(0));
    session.script.end.write_bytes(&frame).await;
    settle().await;

    assert!(!is_registered(&fixtures));
}

#[tokio::test(start_paused = true)]
async fn the_final_pairing_result_of_the_peer_is_delivered_before_the_session_closes() {
    let fixtures = Fixtures::everyone_visible();
    let mut session = open_token_session(&fixtures).await;
    send_message(&session, &pairing_result(true)).await.unwrap();

    send(&mut session, &final_result_record()).await;

    let (records, reason) = drain_to_end(&mut session.inbound).await;
    assert_eq!(records.last(), Some(&SessionInbound::Message(pairing_result(true))));
    assert_eq!(records.len(), 2);
    assert_eq!(reason, SessionEndReason::PairingFinished);
}

async fn open_with_the_final_result_waiting_for_room(fixtures: &Fixtures) -> Session {
    let mut session = open_token_session(fixtures).await;
    send_numbered(&mut session, 0..QUEUE_CAPACITY - 1).await;
    send_message(&session, &pairing_result(true)).await.unwrap();
    send(&mut session, &final_result_record()).await;
    settle().await;
    assert!(is_registered(fixtures));
    session
}

#[tokio::test(start_paused = true)]
async fn a_final_pairing_result_that_waits_for_room_is_delivered_once_there_is_room() {
    let fixtures = Fixtures::everyone_visible();
    let mut session = open_with_the_final_result_waiting_for_room(&fixtures).await;

    let (records, reason) = drain_to_end(&mut session.inbound).await;

    assert_eq!(records.last(), Some(&SessionInbound::Message(pairing_result(true))));
    assert_eq!(records.len(), QUEUE_CAPACITY + 1);
    assert_eq!(reason, SessionEndReason::PairingFinished);
}

#[tokio::test(start_paused = true)]
async fn a_removal_while_the_final_pairing_result_waits_ends_with_untrusted_peer() {
    let fixtures = Fixtures::everyone_visible();
    let mut session = open_with_the_final_result_waiting_for_room(&fixtures).await;

    fixtures.trust_view.remove_device(peer());

    assert_eq!(
        drain_to_end(&mut session.inbound).await,
        (Vec::new(), SessionEndReason::RefusedLocally(ErrorCode::UntrustedPeer))
    );
}

#[tokio::test(start_paused = true)]
async fn the_consumer_learns_the_end_before_the_late_bytes_of_the_peer_are_drained() {
    let fixtures = trusting_fixtures();
    let mut session = open(&fixtures, &presence_intent()).await;
    send_numbered(&mut session, 0..3).await;
    let start = Instant::now();

    fixtures.trust_view.remove_device(peer());

    assert_eq!(
        next_item(&mut session.inbound).await,
        Some(SessionInbound::Ended(SessionEndReason::RefusedLocally(
            ErrorCode::UntrustedPeer
        )))
    );
    assert!(start.elapsed() < Duration::from_secs(1), "{:?}", start.elapsed());
}

#[tokio::test(start_paused = true)]
async fn a_closed_session_drains_the_late_bytes_of_the_peer() {
    let fixtures = trusting_fixtures();
    let mut session = open(&fixtures, &presence_intent()).await;
    session.connection.close();
    settle().await;

    let late = vec![0; 3 << 20];
    let taken = timeout(Duration::from_secs(1), session.script.end.writer.write_all(&late)).await;

    assert!(matches!(taken, Ok(Ok(()))), "{taken:?}");
}

#[tokio::test(start_paused = true)]
async fn a_failed_session_reads_nothing_more() {
    let fixtures = trusting_fixtures();
    let mut session = open(&fixtures, &presence_intent()).await;
    let (_records, reason) = drain_to_end(&mut session.inbound).await;
    settle().await;

    let late = vec![0; 3 << 20];
    let taken = timeout(Duration::from_secs(1), session.script.end.writer.write_all(&late)).await;

    assert_eq!(reason, SessionEndReason::Failed(TransportFailure::SilenceTimeout));
    assert!(!matches!(taken, Ok(Ok(()))), "the late bytes were read");
}

#[tokio::test(start_paused = true)]
async fn a_ping_that_finds_the_writer_queue_full_ends_nothing() {
    let fixtures = trusting_fixtures();
    let mut session = open_over(
        &fixtures,
        DuplexEnd::pair_with_capacity(SMALL_SOCKET_BYTES),
        &presence_intent(),
    )
    .await;
    fill_the_writer_queue(&session).await;

    send(&mut session, &Record::Ping).await;
    send_numbered(&mut session, 0..1).await;

    assert!(is_registered(&fixtures));
    assert_eq!(number_of(&next_item(&mut session.inbound).await.unwrap()), Some(0));
}

async fn assert_the_writer_ends_five_seconds_after_the_close_request(fixtures: &Fixtures, start: Instant) {
    sleep(Duration::from_millis(4_900).saturating_sub(start.elapsed())).await;
    assert!(alive_tasks() > 0, "the pending write was given no time");
    sleep(Duration::from_millis(5_100).saturating_sub(start.elapsed())).await;
    assert_eq!(alive_tasks(), 0, "the session still holds its tasks");
    assert!(!is_registered(fixtures));
}

#[tokio::test(start_paused = true)]
async fn a_revoked_peer_that_does_not_read_holds_the_writer_for_five_seconds() {
    let fixtures = trusting_fixtures();
    let session = open_over(
        &fixtures,
        DuplexEnd::pair_with_capacity(SMALL_SOCKET_BYTES),
        &presence_intent(),
    )
    .await;
    fill_the_writer_queue(&session).await;
    let start = Instant::now();

    fixtures.trust_view.remove_device(peer());

    assert_the_writer_ends_five_seconds_after_the_close_request(&fixtures, start).await;
}

#[tokio::test(start_paused = true)]
async fn a_peer_that_closes_and_does_not_read_holds_the_writer_for_five_seconds() {
    let fixtures = trusting_fixtures();
    let mut session = open_over(
        &fixtures,
        DuplexEnd::pair_with_capacity(SMALL_SOCKET_BYTES),
        &presence_intent(),
    )
    .await;
    for _ in 0..40 {
        send_record(&session, Record::Pong).await.unwrap();
    }
    settle().await;
    let start = Instant::now();

    close_from_the_peer(&mut session).await;

    assert_the_writer_ends_five_seconds_after_the_close_request(&fixtures, start).await;
}

#[tokio::test(start_paused = true)]
async fn a_peer_that_reads_again_in_time_still_gets_the_last_record() {
    let fixtures = trusting_fixtures();
    let mut session = open_over(
        &fixtures,
        DuplexEnd::pair_with_capacity(SMALL_SOCKET_BYTES),
        &presence_intent(),
    )
    .await;
    fill_the_writer_queue(&session).await;

    fixtures.trust_view.remove_device(peer());
    sleep(Duration::from_secs(4)).await;
    let written = records_until_closed(&mut session).await;

    assert_eq!(error_code_of(written.last()), Some(ErrorCode::UntrustedPeer));
}

#[tokio::test(start_paused = true)]
async fn a_writer_failure_ends_a_pairing_session_before_its_later_pairing_deadline() {
    let fixtures = Fixtures::everyone_visible();
    let ends = DuplexEnd::pair_with_capacity(WRITE_STALL_SOCKET_BYTES);
    let mut session = open_token_session_over(&fixtures, ends).await;
    send_record(&session, segment_of(TOO_LARGE_FOR_THE_SOCKET))
        .await
        .unwrap();
    let start = Instant::now();

    for _ in 0..64 {
        sleep(Duration::from_secs(1)).await;
        send(&mut session, &Record::Ping).await;
    }

    assert_open_until(&fixtures, start, Duration::from_secs(65)).await;
    let (_records, reason) = drain_to_end(&mut session.inbound).await;
    assert_eq!(reason, write_stall());
}

#[tokio::test(start_paused = true)]
async fn the_five_seconds_after_a_close_request_cover_all_queued_records_together() {
    let fixtures = trusting_fixtures();
    let mut session = open_over(
        &fixtures,
        DuplexEnd::pair_with_capacity(SMALL_SOCKET_BYTES),
        &presence_intent(),
    )
    .await;
    for _ in 0..20 {
        send_record(&session, segment_of(LARGER_THAN_THE_SMALL_SOCKET))
            .await
            .unwrap();
    }
    close_from_the_peer(&mut session).await;
    let start = Instant::now();

    for _ in 0..4 {
        sleep(Duration::from_secs(1)).await;
        assert_eq!(
            next_sent_record(&mut session).await,
            segment_of(LARGER_THAN_THE_SMALL_SOCKET)
        );
    }

    assert_the_writer_ends_five_seconds_after_the_close_request(&fixtures, start).await;
}
