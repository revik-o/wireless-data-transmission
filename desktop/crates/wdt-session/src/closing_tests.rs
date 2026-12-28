use std::time::Duration;

use futures::StreamExt;
use tokio::io::AsyncReadExt;
use tokio::time::{Instant, sleep, timeout};
use wdt_crypto::DeviceFingerprint;
use wdt_protocol::{ControlMessage, ErrorCode, Record};

use crate::conformance_tests::scripted_peer::{DuplexEnd, EVENT_LIMIT, Fixtures};
use crate::session_harness::*;
use crate::{
    ConnectionIntent, ConnectionPurpose, DuplicateKey, PeerStanding, SessionEndReason, SessionError, SessionInbound,
    StreamIndex, TransportFailure,
};

const TWENTY_FIVE_SECONDS: Duration = Duration::from_secs(25);
const SEGMENT_FRAME_BYTES: usize = 2 + 1 + 12 + LARGER_THAN_THE_SMALL_SOCKET + 16;

fn cancel_text() -> String {
    format!(r#"{{"type":"transferCancel","transferIdentifier":"{TRANSFER}","reason":"userRequested"}}"#)
}

fn cancel_message() -> ControlMessage {
    ControlMessage::decode(cancel_text().as_bytes()).unwrap()
}

fn untrusted() -> SessionEndReason {
    SessionEndReason::RefusedLocally(ErrorCode::UntrustedPeer)
}

async fn open_bound_to_a_transfer(fixtures: &Fixtures) -> Session {
    let mut session = open_small(fixtures, &ConnectionIntent::control()).await;
    send(&mut session, &control_record(OFFER)).await;
    settle().await;
    session
}

async fn take_at_a_steady_pace(session: &mut Session, count: usize, pace: Duration) -> Vec<Record> {
    let mut records = Vec::new();
    for _ in 0..count {
        sleep(pace).await;
        records.push(next_sent_record(session).await);
    }
    records
}

#[tokio::test(start_paused = true)]
async fn a_transfer_cancel_sent_right_before_a_graceful_close_arrives() {
    let fixtures = trusting_fixtures();
    let mut session = open_bound_to_a_transfer(&fixtures).await;

    send_message(&session, &cancel_message()).await.unwrap();
    session.connection.close_gracefully();

    assert_eq!(
        records_until_closed(&mut session).await,
        [control_record(&cancel_text())]
    );
    let (_records, reason) = drain_to_end(&mut session.inbound).await;
    assert_eq!(reason, SessionEndReason::ClosedLocally);
}

#[tokio::test(start_paused = true)]
async fn a_full_queue_with_a_transfer_cancel_at_its_end_arrives_on_a_link_that_takes_25_seconds() {
    let fixtures = trusting_fixtures();
    let mut session = open_bound_to_a_transfer(&fixtures).await;
    queue_segments(&session, QUEUE_CAPACITY).await;
    send_message(&session, &cancel_message()).await.unwrap();
    let start = Instant::now();

    session.connection.close_gracefully();
    let pace = TWENTY_FIVE_SECONDS / 65;
    let records = take_at_a_steady_pace(&mut session, QUEUE_CAPACITY + 1, pace).await;

    let mut expected = numbered_segments(QUEUE_CAPACITY);
    expected.push(control_record(&cancel_text()));
    assert_eq!(records, expected);
    assert!(start.elapsed() > Duration::from_secs(24), "{:?}", start.elapsed());
    assert_eq!(records_until_closed(&mut session).await, Vec::new());
}

#[tokio::test(start_paused = true)]
async fn a_duplicate_session_error_needs_no_room_and_follows_a_full_queue_on_a_25_second_link() {
    let fixtures = trusting_fixtures();
    let mut session = open_small(&fixtures, &presence_intent()).await;
    queue_segments(&session, QUEUE_CAPACITY + 1).await;
    let smaller_initiator = (0..=u8::MAX)
        .map(|seed| DeviceFingerprint::of_public_key(&[seed; 32]))
        .find(|fingerprint| fingerprint.as_bytes() < peer().as_bytes())
        .unwrap();

    let _survivor = fixtures
        .session_registry
        .register(peer(), smaller_initiator, Some(DuplicateKey::Presence))
        .unwrap();
    let pace = TWENTY_FIVE_SECONDS / 66;
    let records = take_at_a_steady_pace(&mut session, QUEUE_CAPACITY + 2, pace).await;

    assert_eq!(records[..=QUEUE_CAPACITY], numbered_segments(QUEUE_CAPACITY + 1));
    assert_eq!(error_code_of(records.last()), Some(ErrorCode::DuplicateSession));
    assert_eq!(records_until_closed(&mut session).await, Vec::new());
}

#[tokio::test(start_paused = true)]
async fn a_record_sent_after_a_close_request_or_still_waiting_for_room_is_refused_to_the_caller() {
    for is_aborted in [false, true] {
        let fixtures = trusting_fixtures();
        let mut session = open_small(&fixtures, &presence_intent()).await;
        queue_segments(&session, QUEUE_CAPACITY + 1).await;

        let start = Instant::now();
        let waiting_send = async {
            let refused = session.connection.send_record(Record::Pong).await;
            assert!(start.elapsed() < Duration::from_secs(1), "{:?}", start.elapsed());
            refused
        };
        let (waiting, ()) = tokio::join!(waiting_send, async {
            settle().await;
            if is_aborted {
                session.connection.abort();
            } else {
                session.connection.close_gracefully();
            }
            assert!(!is_registered(&fixtures));
        });
        let later_record = send_record(&session, Record::Pong).await;
        let later_message = send_message(&session, &cancel_message()).await;

        for refused in [waiting, later_record, later_message] {
            assert!(matches!(refused, Err(SessionError::SessionClosed)), "{refused:?}");
        }
        let written = records_until_closed(&mut session).await;
        assert!(!written.contains(&Record::Pong), "{written:?}");
    }
}

#[tokio::test(start_paused = true)]
async fn a_record_sent_right_after_a_close_request_is_refused_although_the_queue_has_room() {
    let fixtures = trusting_fixtures();
    let session = open(&fixtures, &presence_intent()).await;

    session.connection.close_gracefully();
    let refused = send_record(&session, Record::Pong).await;

    assert!(matches!(refused, Err(SessionError::SessionClosed)), "{refused:?}");
}

#[tokio::test(start_paused = true)]
async fn a_message_refused_after_the_close_request_binds_nothing() {
    let fixtures = trusting_fixtures();
    let called_peer = crate::test_support::key_pair(2).fingerprint();
    fixtures
        .trust_view
        .set_standing(called_peer, PeerStanding::TrustedByPairing);
    let mut session = open_initiator(&fixtures, ConnectionIntent::control()).await;
    let offer = ControlMessage::decode(OFFER.as_bytes()).unwrap();

    fixtures.trust_view.set_standing(called_peer, PeerStanding::Unknown);
    session.connection.close_gracefully();
    let refused = send_message(&session, &offer).await;
    let written = records_until_closed(&mut session).await;

    assert!(matches!(refused, Err(SessionError::SessionClosed)), "{refused:?}");
    assert_eq!(written.len(), 1, "{written:?}");
    assert_eq!(error_code_of(written.last()), Some(ErrorCode::UntrustedPeer));
}

#[tokio::test(start_paused = true)]
async fn a_newer_session_does_not_replace_one_whose_close_was_requested_just_before() {
    for is_dropped in [false, true] {
        let fixtures = trusting_fixtures();
        let mut session = open_bound_to_a_transfer(&fixtures).await;
        queue_segments(&session, 3).await;
        send_message(&session, &cancel_message()).await.unwrap();
        if is_dropped {
            drop(session.connection);
        } else {
            session.connection.close_gracefully();
        }

        let transfer = wdt_protocol::UuidIdentifier::new(TRANSFER.to_owned()).unwrap();
        let _newer = fixtures
            .session_registry
            .register(peer(), peer(), Some(DuplicateKey::ControlOfTransfer(transfer)))
            .unwrap();
        let mut written = Vec::new();
        while let Some(record) = timeout(EVENT_LIMIT, session.script.read_record_until_closed())
            .await
            .unwrap()
        {
            written.push(record);
        }

        let mut expected = numbered_segments(3);
        expected.push(control_record(&cancel_text()));
        assert_eq!(written, expected, "dropped: {is_dropped}");
    }
}

#[tokio::test(start_paused = true)]
async fn a_peer_that_reads_nothing_holds_a_gracefully_closed_session_for_five_seconds() {
    let fixtures = trusting_fixtures();
    let mut session = open_small(&fixtures, &presence_intent()).await;
    queue_segments(&session, 20).await;
    let start = Instant::now();

    session.connection.close_gracefully();

    assert_tasks_end_at(start, Duration::from_secs(5)).await;
    assert!(!is_registered(&fixtures));
    assert_socket_dropped(&mut session).await;
}

#[tokio::test(start_paused = true)]
async fn a_dropped_session_whose_delivery_and_writing_are_both_blocked_ends_after_five_seconds() {
    let fixtures = trusting_fixtures();
    let mut session = open_small(&fixtures, &presence_intent()).await;
    send_numbered(&mut session, 0..MORE_THAN_THE_QUEUE).await;
    queue_segments(&session, 3).await;
    let start = Instant::now();

    drop(session.connection);

    assert_tasks_end_at(start, Duration::from_secs(5)).await;
}

#[tokio::test(start_paused = true)]
async fn a_peer_that_reads_one_byte_a_second_holds_a_closing_session_for_five_seconds() {
    let fixtures = trusting_fixtures();
    let mut session = open_small(&fixtures, &presence_intent()).await;
    queue_segments(&session, 20).await;
    let start = Instant::now();

    session.connection.close_gracefully();
    for _ in 0..4 {
        sleep(Duration::from_secs(1)).await;
        let mut byte = [0_u8; 1];
        session
            .script
            .end
            .reader
            .source_mut()
            .read_exact(&mut byte)
            .await
            .unwrap();
    }

    assert_tasks_end_at(start, Duration::from_secs(5)).await;
}

#[tokio::test(start_paused = true)]
async fn a_write_that_was_in_progress_gets_five_seconds_from_the_close_request() {
    let fixtures = trusting_fixtures();
    let mut session = open_small(&fixtures, &presence_intent()).await;
    queue_segments(&session, 1).await;
    sleep(Duration::from_secs(20)).await;

    session.connection.close_gracefully();
    sleep(Duration::from_millis(4_999)).await;

    assert_eq!(records_until_closed(&mut session).await, numbered_segments(1));
}

#[tokio::test(start_paused = true)]
async fn records_taken_just_inside_both_limits_all_arrive_and_one_taken_too_late_does_not() {
    for (pace_milliseconds, count, expected) in [(4_999, 6, 6), (5_001, 2, 0)] {
        let fixtures = trusting_fixtures();
        let mut session = open_small(&fixtures, &presence_intent()).await;
        queue_segments(&session, count).await;

        session.connection.close_gracefully();
        let mut arrived = Vec::new();
        for _ in 0..count {
            sleep(Duration::from_millis(pace_milliseconds)).await;
            arrived.extend(session.script.read_record_until_closed().await);
        }

        assert_eq!(arrived, numbered_segments(expected), "{pace_milliseconds}");
    }
}

#[tokio::test(start_paused = true)]
async fn a_peer_that_takes_a_record_every_four_seconds_holds_the_session_for_thirty_seconds() {
    let fixtures = trusting_fixtures();
    let mut session = open_small(&fixtures, &presence_intent()).await;
    queue_segments(&session, 20).await;
    let start = Instant::now();

    session.connection.close_gracefully();
    let records = take_at_a_steady_pace(&mut session, 7, Duration::from_secs(4)).await;

    assert_eq!(records, numbered_segments(7));
    assert_tasks_end_at(start, Duration::from_secs(30)).await;
    assert_socket_dropped(&mut session).await;
}

#[tokio::test(start_paused = true)]
async fn the_end_of_the_peers_direction_ends_the_writing_at_once() {
    for close_requested_first in [None, Some(false), Some(true)] {
        let fixtures = trusting_fixtures();
        let mut session = open_small(&fixtures, &presence_intent()).await;
        queue_segments(&session, 20).await;
        match close_requested_first {
            Some(false) => session.connection.close_gracefully(),
            Some(true) => fixtures.trust_view.remove_device(peer()),
            None => {}
        }
        sleep(Duration::from_secs(2)).await;

        close_from_the_peer(&mut session).await;
        settle().await;

        assert_eq!(alive_tasks(), 0, "{close_requested_first:?}");
        assert_eq!(records_until_closed(&mut session).await, Vec::new());
    }
}

#[tokio::test(start_paused = true)]
async fn the_peer_has_five_seconds_from_the_own_end_and_not_from_the_close_request() {
    let fixtures = trusting_fixtures();
    let mut session = open_small(&fixtures, &presence_intent()).await;
    queue_segments(&session, 5).await;
    let start = Instant::now();

    session.connection.close_gracefully();
    take_at_a_steady_pace(&mut session, 5, Duration::from_secs(4)).await;

    assert_tasks_end_at(start, Duration::from_secs(25)).await;
}

#[tokio::test(start_paused = true)]
async fn a_peer_that_trickles_bytes_and_never_ends_is_dropped_five_seconds_after_the_own_end() {
    let fixtures = trusting_fixtures();
    let mut session = open_small(&fixtures, &presence_intent()).await;
    let start = Instant::now();

    session.connection.close_gracefully();
    for _ in 0..4 {
        sleep(Duration::from_secs(1)).await;
        session.script.end.write_bytes(&[7]).await;
    }

    assert_tasks_end_at(start, Duration::from_secs(5)).await;
    assert_socket_dropped(&mut session).await;
}

#[tokio::test(start_paused = true)]
async fn an_abort_a_violation_and_a_newer_session_drop_the_queue_and_the_socket_at_once() {
    for cause in ["abort", "abortOfAGracefulClose", "violation", "replacement"] {
        let fixtures = trusting_fixtures();
        let mut session = open_small(&fixtures, &presence_intent()).await;
        queue_segments(&session, 20).await;
        let mut newer = None;

        match cause {
            "abort" => session.connection.abort(),
            "abortOfAGracefulClose" => {
                session.connection.close_gracefully();
                sleep(Duration::from_secs(1)).await;
                session.connection.abort();
            }
            "violation" => session.script.end.write_bytes(&[0, 1, 0]).await,
            _ => newer = Some(open(&fixtures, &presence_intent()).await),
        }
        settle().await;

        let tasks_of_the_newer_session = if newer.is_some() { TASKS_PER_SESSION } else { 0 };
        assert_eq!(alive_tasks(), tasks_of_the_newer_session, "{cause}");
        assert_socket_dropped(&mut session).await;
        assert_eq!(records_until_closed(&mut session).await, Vec::new(), "{cause}");
        let expected = match cause {
            "abort" | "abortOfAGracefulClose" => SessionEndReason::ClosedLocally,
            "violation" => SessionEndReason::Failed(TransportFailure::ProtocolViolation),
            _ => SessionEndReason::Superseded,
        };
        assert_eq!(drain_to_end(&mut session.inbound).await, (Vec::new(), expected));
    }
}

#[tokio::test(start_paused = true)]
async fn an_abort_hands_out_none_of_the_received_records_that_are_still_queued() {
    let fixtures = trusting_fixtures();
    let mut session = open(&fixtures, &presence_intent()).await;
    send_numbered(&mut session, 0..5).await;

    session.connection.abort();

    assert_eq!(
        drain_to_end(&mut session.inbound).await,
        (Vec::new(), SessionEndReason::ClosedLocally)
    );
}

#[tokio::test(start_paused = true)]
async fn dropping_the_connection_and_a_missed_binding_deadline_write_the_queue_first() {
    for is_dropped in [true, false] {
        let fixtures = Fixtures::everyone_visible();
        let session = open_small(&fixtures, &ConnectionIntent::control()).await;
        queue_segments(&session, 3).await;
        let Session {
            connection,
            mut inbound,
            mut script,
        } = session;
        let connection = (!is_dropped).then_some(connection);
        if connection.is_some() {
            sleep(Duration::from_secs(10)).await;
        }

        let mut written = Vec::new();
        while let Some(record) = script.read_record_until_closed().await {
            written.push(record);
        }

        assert_eq!(written, numbered_segments(3), "dropped: {is_dropped}");
        assert!(matches!(inbound.next().await, Some(SessionInbound::Ended(_))));
    }
}

#[tokio::test(start_paused = true)]
async fn with_a_full_queue_a_bound_control_session_writes_the_cancel_then_untrusted_peer_and_nothing_else() {
    let fixtures = trusting_fixtures();
    let mut session = open_bound_to_a_transfer(&fixtures).await;
    queue_segments(&session, QUEUE_CAPACITY + 1).await;

    fixtures.trust_view.remove_device(peer());
    settle().await;
    let written = records_until_closed(&mut session).await;

    assert_eq!(written.len(), 3, "{written:?}");
    assert_eq!(written[..2], [numbered_segment(0), control_record(&cancel_text())]);
    assert_eq!(error_code_of(written.last()), Some(ErrorCode::UntrustedPeer));
    assert_eq!(drain_to_end(&mut session.inbound).await, (Vec::new(), untrusted()));
}

#[tokio::test(start_paused = true)]
async fn every_other_session_writes_the_untrusted_peer_error_alone() {
    let transfer_data = ConnectionIntent::builder()
        .connection_purpose(ConnectionPurpose::TransferData)
        .transfer_identifier(wdt_protocol::UuidIdentifier::new(TRANSFER.to_owned()).unwrap())
        .stream_index(StreamIndex::new(1).unwrap())
        .build();
    for (intent, first_message) in [
        (presence_intent(), None),
        (transfer_data, None),
        (ConnectionIntent::control(), None),
        (ConnectionIntent::control(), Some(r#"{"type":"pairingRequest"}"#)),
    ] {
        let fixtures = trusting_fixtures();
        fixtures.trust_view.accept_transfer(peer());
        let mut session = open_small(&fixtures, &intent).await;
        if let Some(message) = first_message {
            send(&mut session, &control_record(message)).await;
            settle().await;
        }
        queue_segments(&session, QUEUE_CAPACITY + 1).await;

        fixtures.trust_view.remove_device(peer());
        let written = records_until_closed(&mut session).await;

        assert_eq!(written.len(), 2, "{intent:?} {written:?}");
        assert_eq!(written[0], numbered_segment(0));
        assert_eq!(error_code_of(written.last()), Some(ErrorCode::UntrustedPeer));
    }
}

#[tokio::test(start_paused = true)]
async fn a_removal_that_the_session_has_not_been_told_of_still_gets_the_cancel_before_the_error() {
    for is_closed_by_the_owner in [false, true] {
        let fixtures = trusting_fixtures();
        let mut session = open_bound_to_a_transfer(&fixtures).await;

        fixtures.trust_view.set_standing(peer(), PeerStanding::Unknown);
        if is_closed_by_the_owner {
            session.connection.close_gracefully();
        } else {
            send_record(&session, Record::Pong).await.unwrap();
        }
        let written = records_until_closed(&mut session).await;

        assert_eq!(written.len(), 2, "{written:?}");
        assert_eq!(written[0], control_record(&cancel_text()));
        assert_eq!(error_code_of(written.last()), Some(ErrorCode::UntrustedPeer));
    }
}

#[tokio::test(start_paused = true)]
async fn a_trust_change_during_a_graceful_close_stops_the_queue_and_sends_no_cancel() {
    for queued in [1, 20] {
        let fixtures = trusting_fixtures();
        let mut session = open_bound_to_a_transfer(&fixtures).await;
        queue_segments(&session, queued).await;

        session.connection.close_gracefully();
        sleep(Duration::from_secs(1)).await;
        fixtures.trust_view.remove_device(peer());
        let written = records_until_closed(&mut session).await;

        assert_eq!(written.len(), 2, "{queued} {written:?}");
        assert_eq!(written[0], numbered_segment(0));
        assert_eq!(error_code_of(written.last()), Some(ErrorCode::UntrustedPeer));
    }
}

#[tokio::test(start_paused = true)]
async fn a_removal_in_the_same_instant_after_a_graceful_close_request_sends_no_cancel() {
    let fixtures = trusting_fixtures();
    let mut session = open_bound_to_a_transfer(&fixtures).await;

    session.connection.close_gracefully();
    fixtures.trust_view.remove_device(peer());
    let written = records_until_closed(&mut session).await;

    assert_eq!(written.len(), 1, "{written:?}");
    assert_eq!(error_code_of(written.last()), Some(ErrorCode::UntrustedPeer));
}

#[tokio::test(start_paused = true)]
async fn a_trust_change_during_a_graceful_close_does_not_restart_the_limits() {
    let fixtures = trusting_fixtures();
    let mut session = open_over(
        &fixtures,
        DuplexEnd::pair_with_capacity(SMALL_SOCKET_BYTES),
        &presence_intent(),
    )
    .await;
    queue_segments(&session, 20).await;
    let start = Instant::now();

    session.connection.close_gracefully();
    take_at_a_steady_pace(&mut session, 7, Duration::from_secs(4)).await;
    sleep(Duration::from_millis(500)).await;
    fixtures.trust_view.remove_device(peer());
    let mut rest_of_the_pending_segment = [0_u8; SEGMENT_FRAME_BYTES - SMALL_SOCKET_BYTES];
    session
        .script
        .end
        .reader
        .source_mut()
        .read_exact(&mut rest_of_the_pending_segment)
        .await
        .unwrap();

    assert_tasks_end_at(start, Duration::from_secs(30)).await;
}

#[tokio::test(start_paused = true)]
async fn a_close_asked_after_the_peer_closed_hands_out_none_of_the_records_that_are_still_queued() {
    let fixtures = trusting_fixtures();
    let mut session = open(&fixtures, &presence_intent()).await;
    send_numbered(&mut session, 0..3).await;
    close_from_the_peer(&mut session).await;
    settle().await;

    session.connection.close_gracefully();

    assert_eq!(
        drain_to_end(&mut session.inbound).await,
        (Vec::new(), SessionEndReason::PeerClosed)
    );
}

#[tokio::test(start_paused = true)]
async fn a_send_that_was_given_a_place_and_is_not_polled_holds_no_closing_session() {
    for is_aborted_later in [false, true] {
        let fixtures = trusting_fixtures();
        let session = open_small(&fixtures, &presence_intent()).await;
        queue_segments(&session, QUEUE_CAPACITY + 1).await;
        let Session {
            connection,
            inbound: _inbound,
            mut script,
        } = session;
        let mut waiting_send = std::pin::pin!(connection.send_record(Record::Pong));
        assert!(futures::poll!(waiting_send.as_mut()).is_pending());
        let mut written = vec![timeout(EVENT_LIMIT, script.read_record()).await.unwrap()];
        settle().await;

        connection.close_gracefully();
        for _ in 0..QUEUE_CAPACITY {
            written.push(timeout(EVENT_LIMIT, script.read_record()).await.unwrap());
        }
        sleep(Duration::from_secs(1)).await;
        if is_aborted_later {
            connection.abort();
        }

        assert_eq!(records_written_to(&mut script).await, Vec::new());
        assert_eq!(written, numbered_segments(QUEUE_CAPACITY + 1));
        sleep(Duration::from_secs(5)).await;
        assert_eq!(alive_tasks(), 0, "aborted later: {is_aborted_later}");
        assert!(matches!(waiting_send.await, Err(SessionError::SessionClosed)));
    }
}

#[tokio::test(start_paused = true)]
async fn the_error_that_a_session_owes_is_written_although_its_owner_closes_before_the_reader_runs() {
    for (is_over_the_limit, is_dropped) in [(false, false), (false, true), (true, false), (true, true)] {
        let fixtures = trusting_fixtures();
        let held: Vec<_> = (0..if is_over_the_limit { 8 } else { 0 })
            .map(|_| fixtures.session_registry.register(peer(), peer(), None).unwrap())
            .collect();
        let session = open(&fixtures, &presence_intent()).await;
        let smaller_initiator = (0..=u8::MAX)
            .map(|seed| DeviceFingerprint::of_public_key(&[seed; 32]))
            .find(|fingerprint| fingerprint.as_bytes() < peer().as_bytes())
            .unwrap();
        let expected = if is_over_the_limit {
            ErrorCode::LimitExceeded
        } else {
            settle().await;
            let _survivor = fixtures
                .session_registry
                .register(peer(), smaller_initiator, Some(DuplicateKey::Presence))
                .unwrap();
            ErrorCode::DuplicateSession
        };
        let Session {
            connection,
            inbound: _inbound,
            mut script,
        } = session;

        let kept_connection = if is_dropped {
            drop(connection);
            None
        } else {
            connection.close_gracefully();
            Some(connection)
        };
        let written = records_written_to(&mut script).await;

        assert_eq!(written.len(), 1, "{expected:?} dropped: {is_dropped} {written:?}");
        assert_eq!(error_code_of(written.last()), Some(expected), "dropped: {is_dropped}");
        drop((held, kept_connection));
    }
}

#[tokio::test(start_paused = true)]
async fn a_replaced_session_stays_aborted_although_its_owner_closes_before_the_reader_runs() {
    let fixtures = trusting_fixtures();
    let mut session = open(&fixtures, &presence_intent()).await;
    settle().await;
    send_record(&session, Record::Pong).await.unwrap();
    let _newer = fixtures
        .session_registry
        .register(peer(), peer(), Some(DuplicateKey::Presence))
        .unwrap();

    session.connection.close_gracefully();

    assert_eq!(records_until_closed(&mut session).await, Vec::new());
}
