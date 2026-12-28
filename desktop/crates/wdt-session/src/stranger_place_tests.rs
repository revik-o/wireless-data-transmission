use std::sync::{Arc, Mutex};

use futures::StreamExt;
use tokio::io::AsyncWriteExt;
use tokio::sync::mpsc;
use tokio::time::timeout;
use wdt_protocol::{ErrorCode, Record};

use crate::conformance_tests::scripted_peer::{DuplexEnd, EVENT_LIMIT, Fixtures, ScriptedPeer};
use crate::session_harness::*;
use crate::session_listener::ESTABLISHED_QUEUE_CAPACITY;
use crate::stranger_tests::*;
use crate::test_support::key_pair;
use crate::{
    ConnectionIntent, ConnectionPurpose, PeerStanding, SessionEndReason, SessionError, SessionInbound, TransportFailure,
};

const ROOMY: usize = 1 << 20;
const TRUSTED: u8 = 1;
const FIRST_STRANGER: u8 = 10;

fn places(fixtures: &Fixtures, is_token: bool) -> usize {
    if is_token {
        fixtures.connection_limits.token_session_count()
    } else {
        fixtures.connection_limits.unknown_session_count()
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
enum Way {
    ClosedByThisSide,
    ClosedByThePeer,
    LetGo,
}

async fn open_holding_a_place(fixtures: &Fixtures, is_token: bool, capacity: usize) -> Session {
    let ends = DuplexEnd::pair_with_capacity(capacity);
    if !is_token {
        return open_over(fixtures, ends, &ConnectionIntent::control()).await;
    }
    let mut session = open_token_session_over(fixtures, ends).await;
    next_item(&mut session.inbound).await;
    session
}

#[tokio::test(start_paused = true)]
async fn the_place_is_free_at_the_close_request_when_the_consumer_waits_while_the_close_still_writes() {
    for is_token in [false, true] {
        let fixtures = Fixtures::everyone_visible();
        let session = open_holding_a_place(&fixtures, is_token, SMALL_SOCKET_BYTES).await;
        queue_segments(&session, 3).await;
        let Session {
            connection,
            mut inbound,
            mut script,
        } = session;
        let waiting = tokio::spawn(async move { (inbound.next().await, inbound) });
        run_ready_tasks().await;
        assert_eq!(places(&fixtures, is_token), 1);

        connection.close_gracefully();
        run_ready_tasks().await;

        assert_eq!(places(&fixtures, is_token), 0, "token: {is_token}");
        let (item, _inbound) = timeout(EVENT_LIMIT, waiting)
            .await
            .expect("the consumer got nothing")
            .unwrap();
        assert_eq!(item, Some(SessionInbound::Ended(SessionEndReason::ClosedLocally)));
        assert_eq!(records_written_to(&mut script).await, numbered_segments(3));
    }
}

#[tokio::test(start_paused = true)]
async fn the_place_is_held_until_the_consumer_has_the_end_or_lets_the_closed_session_go() {
    for is_token in [false, true] {
        for way in [Way::ClosedByThisSide, Way::ClosedByThePeer, Way::LetGo] {
            let case = format!("{way:?}, token: {is_token}");
            let fixtures = Fixtures::everyone_visible();
            let mut session = open_holding_a_place(&fixtures, is_token, ROOMY).await;
            send_numbered(&mut session, 0..2).await;
            let in_the_hands = next_item(&mut session.inbound).await.unwrap();

            if way == Way::ClosedByThePeer {
                close_from_the_peer(&mut session).await;
            } else {
                session.connection.close_gracefully();
            }
            settle().await;

            assert_eq!(number_of(&in_the_hands), Some(0));
            assert_eq!(places(&fixtures, is_token), 1, "{case}");
            if way == Way::LetGo {
                drop(session.inbound);
            } else {
                if way == Way::ClosedByThePeer {
                    let queued = next_item(&mut session.inbound).await.unwrap();
                    assert_eq!(number_of(&queued), Some(1));
                    assert_eq!(places(&fixtures, is_token), 1, "{case}");
                }
                let end = next_item(&mut session.inbound).await;
                assert!(matches!(end, Some(SessionInbound::Ended(_))), "{case}: {end:?}");
            }
            assert_eq!(places(&fixtures, is_token), 0, "{case}");
        }
    }
}

#[tokio::test(start_paused = true)]
async fn letting_an_open_session_go_requests_the_graceful_close_and_only_then_frees_the_place() {
    for is_token in [false, true] {
        let fixtures = Fixtures::everyone_visible();
        let mut session = open_holding_a_place(&fixtures, is_token, SMALL_SOCKET_BYTES).await;
        queue_segments(&session, 3).await;
        run_ready_tasks().await;
        assert_eq!(places(&fixtures, is_token), 1);
        assert!(is_registered(&fixtures));
        let places_at_the_close_request = Arc::new(Mutex::new(Vec::new()));
        let recorded = Arc::clone(&places_at_the_close_request);
        let limits = Arc::clone(&fixtures.connection_limits);
        fixtures.trust_view.observe_identity_generation_reads(move || {
            let held = limits.unknown_session_count() + limits.token_session_count();
            recorded.lock().unwrap().push(held);
        });

        drop(session.inbound);

        let seen = places_at_the_close_request.lock().unwrap().clone();
        assert_eq!(seen, [1], "token: {is_token}");

        assert_eq!(places(&fixtures, is_token), 0, "token: {is_token}");
        assert!(!is_registered(&fixtures));
        let refused = timeout(EVENT_LIMIT, session.connection.send_record(Record::Pong))
            .await
            .expect("the record was neither taken nor refused");
        assert!(matches!(refused, Err(SessionError::SessionClosed)));
        assert_eq!(records_written_to(&mut session.script).await, numbered_segments(3));
    }
}

#[tokio::test(start_paused = true)]
async fn the_end_of_a_session_whose_reader_panicked_arrives_only_after_its_abort_is_requested() {
    let fixtures = Fixtures::everyone_visible();
    let Stranger { session, socket } = accept(&fixtures, FIRST_STRANGER).await;
    let Session {
        connection,
        mut inbound,
        mut script,
    } = session;
    let consumer = tokio::spawn(async move {
        let end = inbound.next().await;
        (end, connection.send_record(Record::Pong).await)
    });
    run_ready_tasks().await;

    socket.break_reading();
    send_from(&mut script, &Record::Ping).await;
    let (end, sent_after_the_end) = timeout(EVENT_LIMIT, consumer)
        .await
        .expect("the consumer got nothing")
        .unwrap();

    let failed = SessionEndReason::Failed(TransportFailure::Unexpected);
    assert_eq!(end, Some(SessionInbound::Ended(failed)));
    assert!(matches!(sent_after_the_end, Err(SessionError::SessionClosed)));
    assert_eq!(places(&fixtures, false), 0);
    run_ready_tasks().await;
    assert!(socket.is_reset());
}

async fn send_from(script: &mut ScriptedPeer, record: &Record) {
    let frame = script.seal_frame(record);
    script.end.write_bytes(&frame).await;
}

#[tokio::test(start_paused = true)]
async fn strangers_whose_ended_sessions_wait_for_a_hanging_consumer_keep_the_four_places() {
    for is_taken in [false, true] {
        let fixtures = Fixtures::everyone_visible();
        fixtures
            .trust_view
            .set_standing(key_pair(TRUSTED).fingerprint(), PeerStanding::TrustedByPairing);
        let token = wdt_protocol::PairingToken::new(TOKEN.to_owned()).unwrap();
        fixtures.trust_view.set_valid_token(token.clone());
        let (established, mut connections) = mpsc::channel(ESTABLISHED_QUEUE_CAPACITY);
        let control = ConnectionIntent::control();
        let record_count = STRANGER_QUEUE_CAPACITY + usize::from(is_taken);
        let mut hanging = Vec::new();
        for seed in FIRST_STRANGER..FIRST_STRANGER + 4 {
            let (mut script, _socket) = arrive(&fixtures, seed, &control, &established).await;
            for number in 0..record_count {
                send_from(&mut script, &numbered_record(number)).await;
            }
            if is_taken {
                let mut connection = next_connection(&mut connections).await;
                let mut inbound = connection.subscribe().unwrap();
                next_item(&mut inbound).await;
                hanging.push((connection, inbound));
            }
            timeout(EVENT_LIMIT, script.end.writer.shutdown())
                .await
                .expect("the peer could not close")
                .unwrap();
            run_ready_tasks().await;
        }
        assert_eq!(places(&fixtures, false), 4, "taken: {is_taken}");

        let (mut fifth, _socket) = knock(
            &fixtures,
            FIRST_STRANGER + 4,
            ROOMY,
            established.clone(),
            permit_for(&fixtures, FIRST_STRANGER + 4),
        );
        fifth.play_until_message_three().await;
        send_message_three(&mut fifth, &control).await;
        assert_eq!(
            error_code_of(Some(&fifth.read_record().await)),
            Some(ErrorCode::LimitExceeded)
        );
        let shown = ConnectionIntent::builder()
            .connection_purpose(ConnectionPurpose::Control)
            .pairing_token(token)
            .build();
        let (mut trusted, _trusted_socket) = arrive(&fixtures, TRUSTED, &control, &established).await;
        let (mut pairing, _pairing_socket) = arrive(&fixtures, FIRST_STRANGER + 5, &shown, &established).await;
        assert_answers_a_ping(&mut trusted).await;
        assert_answers_a_ping(&mut pairing).await;

        if !is_taken {
            for _ in 0..4 {
                let mut connection = next_connection(&mut connections).await;
                let inbound = connection.subscribe().unwrap();
                hanging.push((connection, inbound));
            }
        }
        for (_connection, inbound) in &mut hanging {
            let (records, reason) = drain_to_end(inbound).await;
            assert_eq!(records.len(), record_count - usize::from(is_taken));
            assert_eq!(reason, SessionEndReason::PeerClosed);
        }
        assert_eq!(places(&fixtures, false), 0, "taken: {is_taken}");
    }
}
