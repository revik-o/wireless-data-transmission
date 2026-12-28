use std::net::Ipv4Addr;
use std::sync::Arc;
use std::time::Duration;

use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::sync::mpsc;
use tokio::task::yield_now;
use tokio::time::{Instant, sleep, sleep_until, timeout};
use wdt_crypto::NoiseRole;
use wdt_protocol::{ErrorCode, Record};

use crate::conformance_tests::scripted_peer::{EVENT_LIMIT, Fixtures, InitiatorScript, ScriptedPeer, framed};
use crate::observed_transport::{ObservedSocket, observed_ends};
use crate::session_harness::*;
use crate::session_listener::ESTABLISHED_QUEUE_CAPACITY;
use crate::test_support::{key_pair, sample_device_hello};
use crate::{
    ConnectionIntent, IncomingConnection, PeerStanding, PendingHandshakePermit, SessionConnection, SessionEndReason,
    TransportFailure,
};

const FIVE_SECONDS: Duration = Duration::from_secs(5);
const MILLISECOND: Duration = Duration::from_millis(1);
const ROOMY: usize = 1 << 20;
pub(crate) const SMALLER_THAN_AN_ERROR: usize = 32;
const TRUSTED: u8 = 1;
const FIRST_STRANGER: u8 = 10;
const FIRST_NEIGHBOUR: u8 = 20;
const ONE_ADDRESS: Ipv4Addr = Ipv4Addr::new(192, 168, 1, 1);

pub(crate) struct Stranger {
    pub(crate) session: Session,
    pub(crate) socket: Arc<ObservedSocket>,
}

pub(crate) struct Refused {
    pub(crate) script: ScriptedPeer,
    pub(crate) socket: Arc<ObservedSocket>,
}

pub(crate) fn permit_for(fixtures: &Fixtures, seed: u8) -> PendingHandshakePermit {
    let address = Ipv4Addr::new(192, 168, 2, seed);
    fixtures
        .connection_limits
        .admit_connection(address)
        .expect("the connection was closed at accept")
}

pub(crate) fn knock(
    fixtures: &Fixtures,
    seed: u8,
    capacity: usize,
    established: mpsc::Sender<SessionConnection>,
    permit: PendingHandshakePermit,
) -> (ScriptedPeer, Arc<ObservedSocket>) {
    let (frames, sink, peer_end, socket) = observed_ends(capacity);
    let connection = IncomingConnection::builder()
        .context(fixtures.context())
        .local_device_hello(sample_device_hello())
        .frames(frames)
        .sink(sink)
        .established(established)
        .permit(permit)
        .build();
    tokio::spawn(connection.serve());
    (
        ScriptedPeer::new(peer_end, &key_pair(seed), NoiseRole::Initiator),
        socket,
    )
}

pub(crate) async fn run_ready_tasks() {
    for _ in 0..200 {
        yield_now().await;
    }
}

pub(crate) async fn play(script: &mut ScriptedPeer, intent: &ConnectionIntent) {
    let payload = intent.encode().unwrap();
    script
        .play_initiator(&InitiatorScript::builder().intent_payload(&payload).build())
        .await;
}

pub(crate) async fn send_message_three(script: &mut ScriptedPeer, intent: &ConnectionIntent) {
    let message_three = script.handshake_message(&intent.encode().unwrap());
    script.end.write_bytes(&framed(&message_three)).await;
    script.finish_handshake();
    run_ready_tasks().await;
}

pub(crate) async fn accept_over(fixtures: &Fixtures, seed: u8, capacity: usize) -> Stranger {
    let (established, mut connections) = mpsc::channel(1);
    let (mut script, socket) = knock(fixtures, seed, capacity, established, permit_for(fixtures, seed));
    play(&mut script, &ConnectionIntent::control()).await;
    let _device_hello = script.read_record().await;
    let mut connection = connections.recv().await.expect("the session was not allowed");
    let inbound = connection.subscribe().unwrap();
    run_ready_tasks().await;
    Stranger {
        session: Session {
            connection,
            inbound,
            script,
        },
        socket,
    }
}

pub(crate) async fn accept(fixtures: &Fixtures, seed: u8) -> Stranger {
    accept_over(fixtures, seed, ROOMY).await
}

pub(crate) async fn refuse(fixtures: &Fixtures, seed: u8, capacity: usize) -> Refused {
    let (established, _connections) = mpsc::channel(1);
    let (mut script, socket) = knock(fixtures, seed, capacity, established, permit_for(fixtures, seed));
    script.play_until_message_three().await;
    send_message_three(&mut script, &presence_intent()).await;
    Refused { script, socket }
}

async fn close(stranger: &mut Stranger) {
    stranger.session.connection.close_gracefully();
    run_ready_tasks().await;
    drain_to_end(&mut stranger.session.inbound).await;
}

async fn closing_strangers(fixtures: &Fixtures, seeds: std::ops::Range<u8>) -> Vec<Stranger> {
    let mut strangers = Vec::new();
    for seed in seeds {
        let mut stranger = accept(fixtures, seed).await;
        close(&mut stranger).await;
        strangers.push(stranger);
    }
    strangers
}

fn gone(sockets: &[Arc<ObservedSocket>]) -> Vec<usize> {
    (0..sockets.len()).filter(|index| sockets[*index].is_gone()).collect()
}

async fn assert_the_rest_keep_five_seconds(start: Instant, sockets: &[Arc<ObservedSocket>], evicted: usize) {
    let first_evicted: Vec<usize> = (0..evicted).collect();
    assert_eq!(Instant::now(), start, "time passed");
    assert_eq!(gone(sockets), first_evicted);
    assert!(sockets[..evicted].iter().all(|socket| socket.is_reset()));
    sleep_until(start + FIVE_SECONDS - MILLISECOND).await;
    assert_eq!(gone(sockets), first_evicted);
    sleep_until(start + FIVE_SECONDS + MILLISECOND).await;
    assert_eq!(gone(sockets).len(), sockets.len());
}

#[tokio::test(start_paused = true)]
async fn of_more_than_eight_strangers_that_never_end_their_direction_the_first_closed_are_reset_at_once() {
    for is_refused in [false, true] {
        let fixtures = Fixtures::everyone_visible();
        let start = Instant::now();
        let mut sockets = Vec::new();
        let mut kept: (Vec<Stranger>, Vec<Refused>) = (Vec::new(), Vec::new());

        for number in 0..10_u8 {
            if is_refused {
                let refused = refuse(&fixtures, FIRST_STRANGER + number, ROOMY).await;
                sockets.push(Arc::clone(&refused.socket));
                kept.1.push(refused);
            } else {
                let mut stranger = accept(&fixtures, FIRST_STRANGER + number).await;
                close(&mut stranger).await;
                sockets.push(Arc::clone(&stranger.socket));
                kept.0.push(stranger);
            }
            let expected: Vec<usize> = (0..usize::from(number).saturating_sub(7)).collect();
            assert_eq!(gone(&sockets), expected, "refused: {is_refused}");
        }

        assert_the_rest_keep_five_seconds(start, &sockets, 2).await;
        assert!(sockets.iter().all(|socket| socket.is_reset()));
        assert_eq!(alive_tasks(), 0);
        assert_eq!(fixtures.connection_limits.closing_stranger_count(), 0);
        assert_eq!(fixtures.connection_limits.unknown_session_count(), 0);
    }
}

#[tokio::test(start_paused = true)]
async fn of_nine_strangers_that_take_their_last_records_slowly_the_first_is_cut_at_once() {
    for is_removed in [false, true] {
        let fixtures = Fixtures::everyone_visible();
        let start = Instant::now();
        let mut strangers = Vec::new();

        for seed in FIRST_STRANGER..FIRST_STRANGER + 9 {
            let mut stranger = accept_over(&fixtures, seed, SMALL_SOCKET_BYTES).await;
            queue_segments(&stranger.session, 3).await;
            if is_removed {
                fixtures.trust_view.remove_device(key_pair(seed).fingerprint());
                run_ready_tasks().await;
                drain_to_end(&mut stranger.session.inbound).await;
            } else {
                close(&mut stranger).await;
            }
            strangers.push(stranger);
        }

        let sockets: Vec<_> = strangers.iter().map(|stranger| Arc::clone(&stranger.socket)).collect();
        let start_of_waiting = Instant::now();
        assert!(start_of_waiting - start < FIVE_SECONDS / 100);
        assert_eq!(gone(&sockets), [0], "removed: {is_removed}");
        assert!(sockets[0].is_reset());
        sleep_until(start + FIVE_SECONDS - MILLISECOND).await;
        assert_eq!(gone(&sockets), [0]);
        sleep_until(start_of_waiting + FIVE_SECONDS + MILLISECOND).await;
        assert_eq!(gone(&sockets).len(), sockets.len());
        assert_eq!(alive_tasks(), 0);
    }
}

#[tokio::test(start_paused = true)]
async fn a_refusal_that_is_still_being_written_is_cut_at_once() {
    let fixtures = Fixtures::everyone_visible();
    let start = Instant::now();
    let mut refused = Vec::new();

    for seed in FIRST_STRANGER..FIRST_STRANGER + 9 {
        refused.push(refuse(&fixtures, seed, SMALLER_THAN_AN_ERROR).await);
    }

    let sockets: Vec<_> = refused.iter().map(|refused| Arc::clone(&refused.socket)).collect();
    assert_eq!(Instant::now(), start, "time passed");
    assert_eq!(gone(&sockets), [0]);
    assert!(sockets[0].is_reset());
}

#[tokio::test(start_paused = true)]
async fn an_abort_by_the_consumer_in_the_wait_for_the_peers_end_shortens_nothing() {
    let fixtures = Fixtures::everyone_visible();
    let mut stranger = accept(&fixtures, FIRST_STRANGER).await;
    let start = Instant::now();
    close(&mut stranger).await;
    assert_eq!(records_until_closed(&mut stranger.session).await, Vec::new());

    stranger.session.connection.abort();
    run_ready_tasks().await;

    assert!(!stranger.socket.is_gone());
    assert_the_rest_keep_five_seconds(start, &[Arc::clone(&stranger.socket)], 0).await;
    assert!(stranger.socket.is_reset());
    assert_eq!(fixtures.connection_limits.closing_stranger_count(), 0);
}

#[tokio::test(start_paused = true)]
async fn trusted_and_outgoing_connections_neither_count_nor_are_aborted() {
    let fixtures = trusting_fixtures();
    let start = Instant::now();
    let mut trusted = accept(&fixtures, TRUSTED).await;
    close(&mut trusted).await;
    let mut outgoing = open_initiator(&fixtures, ConnectionIntent::control()).await;
    outgoing.connection.close_gracefully();
    run_ready_tasks().await;
    let trusted_refusal = {
        fixtures.trust_view.set_standing(peer(), PeerStanding::TrustedFromOffer);
        let refused = refuse(&fixtures, TRUSTED, ROOMY).await;
        fixtures.trust_view.set_standing(peer(), PeerStanding::TrustedByPairing);
        refused
    };
    assert_eq!(fixtures.connection_limits.closing_stranger_count(), 0);

    let strangers = closing_strangers(&fixtures, FIRST_STRANGER..FIRST_STRANGER + 9).await;

    assert_eq!(fixtures.connection_limits.closing_stranger_count(), 8);
    assert!(!trusted.socket.is_gone());
    assert!(!trusted_refusal.socket.is_gone());
    assert!(strangers[0].socket.is_reset());
    assert!(strangers[1..].iter().all(|stranger| !stranger.socket.is_gone()));
    sleep_until(start + FIVE_SECONDS - MILLISECOND).await;
    assert!(!trusted.socket.is_gone() && !trusted_refusal.socket.is_gone());
    assert!(outgoing.script.end.writer.write_all(b"late").await.is_ok());
    sleep_until(start + FIVE_SECONDS + MILLISECOND).await;
    assert_socket_dropped(&mut outgoing).await;
}

#[tokio::test(start_paused = true)]
async fn a_just_removed_device_still_gets_its_transfer_cancel_and_untrusted_peer() {
    let fixtures = trusting_fixtures();
    let mut trusted = accept(&fixtures, TRUSTED).await;
    send(&mut trusted.session, &control_record(OFFER)).await;
    run_ready_tasks().await;
    let strangers = closing_strangers(&fixtures, FIRST_STRANGER..FIRST_STRANGER + 8).await;

    fixtures.trust_view.remove_device(peer());
    run_ready_tasks().await;
    let _ninth = closing_strangers(&fixtures, FIRST_STRANGER + 8..FIRST_STRANGER + 9).await;

    let written = records_until_closed(&mut trusted.session).await;
    assert_eq!(written.len(), 2, "{written:?}");
    assert_eq!(
        written[0],
        control_record(&format!(
            r#"{{"type":"transferCancel","transferIdentifier":"{TRANSFER}","reason":"userRequested"}}"#
        ))
    );
    assert_eq!(error_code_of(written.last()), Some(ErrorCode::UntrustedPeer));
    assert!(strangers[0].socket.is_reset());
    sleep(FIVE_SECONDS + MILLISECOND).await;
    assert!(trusted.socket.is_gone() && !trusted.socket.is_reset());
}

#[tokio::test(start_paused = true)]
async fn a_stranger_refused_over_the_session_limit_or_after_an_identity_reset_counts() {
    let fixtures = Fixtures::everyone_visible();
    let mut open_strangers = Vec::new();
    for seed in FIRST_STRANGER..FIRST_STRANGER + 4 {
        open_strangers.push(accept(&fixtures, seed).await);
    }
    let (established, _connections) = mpsc::channel(1);
    let (mut script, over_the_limit) = knock(
        &fixtures,
        FIRST_STRANGER + 4,
        ROOMY,
        established.clone(),
        permit_for(&fixtures, FIRST_STRANGER + 4),
    );
    script.play_until_message_three().await;
    send_message_three(&mut script, &ConnectionIntent::control()).await;
    assert_eq!(
        error_code_of(Some(&script.read_record().await)),
        Some(ErrorCode::LimitExceeded)
    );
    assert_eq!(fixtures.connection_limits.closing_stranger_count(), 1);
    assert!(!over_the_limit.is_gone());

    let (mut script, after_reset) = knock(
        &fixtures,
        FIRST_STRANGER + 5,
        ROOMY,
        established,
        permit_for(&fixtures, FIRST_STRANGER + 5),
    );
    script.play_until_message_three().await;
    fixtures.trust_view.reset_identity();
    run_ready_tasks().await;
    let counted_before = fixtures.connection_limits.closing_stranger_count();
    send_message_three(&mut script, &ConnectionIntent::control()).await;

    assert_eq!(
        error_code_of(Some(&script.read_record().await)),
        Some(ErrorCode::UntrustedPeer)
    );
    assert_eq!(fixtures.connection_limits.closing_stranger_count(), counted_before + 1);
    assert!(!after_reset.is_gone());
}

#[tokio::test(start_paused = true)]
async fn a_place_is_free_again_on_every_path_that_closes_the_socket() {
    for path in [
        "peerEnd",
        "time",
        "abort",
        "drop",
        "refusal",
        "writerPanic",
        "readerPanic",
    ] {
        let fixtures = Fixtures::everyone_visible();
        let count = || fixtures.connection_limits.closing_stranger_count();
        if path == "refusal" {
            let refused = refuse(&fixtures, FIRST_STRANGER, ROOMY).await;
            assert_eq!(count(), 1, "{path}");
            drop(refused.script);
            run_ready_tasks().await;
        } else {
            let mut stranger = accept_over(&fixtures, FIRST_STRANGER, SMALL_SOCKET_BYTES).await;
            queue_segments(&stranger.session, 3).await;
            if path == "drop" {
                drop(stranger.session.connection);
            } else {
                stranger.session.connection.close_gracefully();
                run_ready_tasks().await;
                assert_eq!(count(), 1, "{path}");
                match path {
                    "peerEnd" => drop(stranger.session.script),
                    "abort" => stranger.session.connection.abort(),
                    "writerPanic" => {
                        stranger.socket.break_writing();
                        let mut taken = [0_u8; 100];
                        stranger
                            .session
                            .script
                            .end
                            .reader
                            .source_mut()
                            .read_exact(&mut taken)
                            .await
                            .unwrap();
                    }
                    "readerPanic" => {
                        stranger.socket.break_reading();
                        stranger.session.script.end.write_bytes(&[0]).await;
                    }
                    _ => {}
                }
            }
            run_ready_tasks().await;
            if matches!(path, "time" | "drop") {
                assert_eq!(count(), 1, "{path}");
                sleep(FIVE_SECONDS + MILLISECOND).await;
            }
            assert!(stranger.socket.is_gone(), "{path}");
            assert!(path != "writerPanic" || stranger.socket.is_reset());
        }

        assert_eq!(count(), 0, "{path}");
        assert_eq!(alive_tasks(), 0, "{path}");
    }
}

#[tokio::test(start_paused = true)]
async fn an_abort_as_the_first_close_request_takes_no_place() {
    let fixtures = Fixtures::everyone_visible();
    let waiting = closing_strangers(&fixtures, FIRST_STRANGER..FIRST_STRANGER + 8).await;
    let aborted = accept(&fixtures, FIRST_STRANGER + 8).await;

    aborted.session.connection.abort();
    run_ready_tasks().await;

    assert!(aborted.socket.is_reset());
    assert!(waiting.iter().all(|stranger| !stranger.socket.is_gone()));
}

#[tokio::test(start_paused = true)]
async fn a_writer_that_panics_ends_its_session_at_once_although_the_peer_keeps_pinging() {
    for delivered in [0, MORE_THAN_THE_QUEUE] {
        let fixtures = trusting_fixtures();
        let mut session = accept(&fixtures, TRUSTED).await;
        send_numbered(&mut session.session, 0..delivered).await;
        run_ready_tasks().await;
        let start = Instant::now();

        session.socket.break_writing();
        session.session.connection.send_record(Record::Pong).await.unwrap();
        run_ready_tasks().await;

        assert_eq!(Instant::now(), start, "time passed");
        assert!(session.socket.is_reset(), "delivered: {delivered}");
        assert_eq!(alive_tasks(), 0, "delivered: {delivered}");
        assert!(!is_registered(&fixtures));
        let (_records, reason) = drain_to_end(&mut session.session.inbound).await;
        assert_eq!(reason, SessionEndReason::Failed(TransportFailure::Unexpected));
    }
}

#[tokio::test(start_paused = true)]
async fn a_reader_that_panics_ends_its_session_at_once_and_resets_the_connection() {
    let fixtures = trusting_fixtures();
    let mut session = accept(&fixtures, TRUSTED).await;
    let start = Instant::now();

    session.socket.break_reading();
    send(&mut session.session, &Record::Ping).await;
    run_ready_tasks().await;

    assert_eq!(Instant::now(), start, "time passed");
    assert!(session.socket.is_reset());
    assert_eq!(alive_tasks(), 0);
    assert!(!is_registered(&fixtures));
    let (_records, reason) = drain_to_end(&mut session.session.inbound).await;
    assert_eq!(reason, SessionEndReason::Failed(TransportFailure::Unexpected));
}

pub(crate) async fn arrive(
    fixtures: &Fixtures,
    seed: u8,
    intent: &ConnectionIntent,
    established: &mpsc::Sender<SessionConnection>,
) -> (ScriptedPeer, Arc<ObservedSocket>) {
    let permit = fixtures
        .connection_limits
        .admit_connection(ONE_ADDRESS)
        .expect("the connection was closed at accept");
    arrive_with(fixtures, seed, intent, established, permit).await
}

pub(crate) async fn arrive_with(
    fixtures: &Fixtures,
    seed: u8,
    intent: &ConnectionIntent,
    established: &mpsc::Sender<SessionConnection>,
    permit: PendingHandshakePermit,
) -> (ScriptedPeer, Arc<ObservedSocket>) {
    let (mut script, socket) = knock(fixtures, seed, ROOMY, established.clone(), permit);
    play(&mut script, intent).await;
    let _device_hello = script.read_record().await;
    run_ready_tasks().await;
    (script, socket)
}

pub(crate) async fn next_connection(connections: &mut mpsc::Receiver<SessionConnection>) -> SessionConnection {
    let connection = timeout(EVENT_LIMIT, connections.recv())
        .await
        .expect("no session was handed over")
        .unwrap();
    run_ready_tasks().await;
    connection
}

pub(crate) async fn assert_answers_a_ping(script: &mut ScriptedPeer) {
    let frame = script.seal_frame(&Record::Ping);
    script.end.write_bytes(&frame).await;
    let answer = timeout(EVENT_LIMIT, script.read_record()).await;
    assert_eq!(answer.expect("the session does not answer"), Record::Pong);
}

#[tokio::test(start_paused = true)]
async fn sessions_behind_a_full_listener_queue_wait_for_the_consumer_as_pending_handshakes() {
    let fixtures = trusting_fixtures();
    let admits = || fixtures.connection_limits.admit_connection(ONE_ADDRESS).is_ok();
    let seeds: Vec<u8> = (FIRST_NEIGHBOUR..FIRST_NEIGHBOUR + 7).collect();
    for seed in &seeds {
        let fingerprint = key_pair(*seed).fingerprint();
        fixtures
            .trust_view
            .set_standing(fingerprint, PeerStanding::TrustedByPairing);
    }
    let session_count = |seed: &u8| fixtures.session_registry.session_count(&key_pair(*seed).fingerprint());
    let intent = ConnectionIntent::control();
    let (established, mut connections) = mpsc::channel(1);
    let mut peers = Vec::new();
    for seed in &seeds[..5] {
        peers.push(arrive(&fixtures, *seed, &intent, &established).await);
    }

    assert!(!admits(), "a fifth pending connection was admitted");

    let mut taken = Vec::new();
    for _ in 0..5 {
        taken.push(next_connection(&mut connections).await);
    }
    for (script, _socket) in &mut peers {
        assert_answers_a_ping(script).await;
    }
    assert!(admits());

    let mut waiting = Vec::new();
    for seed in &seeds[5..] {
        waiting.push(arrive(&fixtures, *seed, &intent, &established).await);
    }
    drop(connections);
    run_ready_tasks().await;
    assert_eq!(fixtures.connection_limits.pending_handshake_count(), 0);
    for (mut script, socket) in waiting {
        assert_eq!(records_written_to(&mut script).await, Vec::new());
        drop(script);
        run_ready_tasks().await;
        assert!(socket.is_gone());
    }
    assert_eq!(
        seeds.iter().map(session_count).collect::<Vec<_>>(),
        [1, 1, 1, 1, 1, 0, 0]
    );
}

#[tokio::test(start_paused = true)]
async fn a_successor_that_finds_the_listener_queue_full_still_reaches_the_consumer() {
    let fixtures = trusting_fixtures();
    let (established, mut connections) = mpsc::channel(1);
    let _first_peer = arrive(&fixtures, TRUSTED, &presence_intent(), &established).await;
    let mut first = next_connection(&mut connections).await;
    let _stranger = arrive(&fixtures, FIRST_STRANGER, &ConnectionIntent::control(), &established).await;

    let (mut second_script, second_socket) = arrive(&fixtures, TRUSTED, &presence_intent(), &established).await;
    assert_eq!(fixtures.connection_limits.pending_handshake_count(), 1);

    let (_records, reason) = drain_to_end(&mut first.subscribe().unwrap()).await;
    assert_eq!(reason, SessionEndReason::Superseded);
    assert!(is_registered(&fixtures));
    assert!(!second_socket.is_gone());
    let filler = next_connection(&mut connections).await;
    assert_eq!(filler.remote_fingerprint, key_pair(FIRST_STRANGER).fingerprint());
    let second = next_connection(&mut connections).await;
    assert_eq!(second.remote_fingerprint, peer());
    assert_eq!(fixtures.connection_limits.pending_handshake_count(), 0);
    assert_answers_a_ping(&mut second_script).await;
}

#[tokio::test(start_paused = true)]
async fn sixteen_sessions_fill_the_listener_queue_and_the_fifth_of_an_address_and_the_17th_in_total_are_closed_at_accept()
 {
    let fixtures = Fixtures::everyone_visible();
    let address = |number: u8| Ipv4Addr::new(192, 168, 3, number);
    let admit = |number: u8| fixtures.connection_limits.admit_connection(address(number));
    let seeds: Vec<u8> = (FIRST_NEIGHBOUR..FIRST_NEIGHBOUR + 32).collect();
    for seed in &seeds {
        let fingerprint = key_pair(*seed).fingerprint();
        fixtures
            .trust_view
            .set_standing(fingerprint, PeerStanding::TrustedByPairing);
    }
    let intent = ConnectionIntent::control();
    let (established, mut connections) = mpsc::channel(ESTABLISHED_QUEUE_CAPACITY);
    let mut peers = Vec::new();
    for (number, seed) in (0..).zip(&seeds[..16]) {
        let permit = admit(100 + number).expect("the connection was closed at accept");
        peers.push(arrive_with(&fixtures, *seed, &intent, &established, permit).await);
    }
    for (number, seed) in (0..).zip(&seeds[16..]) {
        let permit = admit(number / 4).expect("the connection was closed at accept");
        peers.push(arrive_with(&fixtures, *seed, &intent, &established, permit).await);
        assert_eq!(admit(number / 4).is_err(), number % 4 == 3);
    }

    assert_eq!(ESTABLISHED_QUEUE_CAPACITY, 16);
    assert!(admit(200).is_err(), "a 17th pending connection was admitted");

    let mut taken = Vec::new();
    for seed in &seeds {
        let connection = next_connection(&mut connections).await;
        assert_eq!(connection.remote_fingerprint, key_pair(*seed).fingerprint());
        taken.push(connection);
    }
    for (script, _socket) in &mut peers {
        assert_answers_a_ping(script).await;
    }
    assert!(admit(200).is_ok() && admit(0).is_ok());
}

#[tokio::test(start_paused = true)]
async fn a_session_that_ends_while_waiting_keeps_its_place_and_its_records_reach_the_consumer() {
    let fixtures = trusting_fixtures();
    let admit = || fixtures.connection_limits.admit_connection(ONE_ADDRESS);
    let neighbour = key_pair(FIRST_NEIGHBOUR).fingerprint();
    fixtures
        .trust_view
        .set_standing(neighbour, PeerStanding::TrustedByPairing);
    let intent = ConnectionIntent::control();
    let (established, mut connections) = mpsc::channel(1);
    let _first_peer = arrive(&fixtures, FIRST_NEIGHBOUR, &intent, &established).await;
    let _others = [admit(), admit(), admit()];
    let (mut script, _socket) = arrive(&fixtures, TRUSTED, &intent, &established).await;
    for number in 0..3 {
        let frame = script.seal_frame(&numbered_record(number));
        script.end.write_bytes(&frame).await;
    }
    timeout(EVENT_LIMIT, script.end.writer.shutdown())
        .await
        .expect("the peer could not close")
        .unwrap();
    run_ready_tasks().await;

    assert!(!is_registered(&fixtures));
    assert!(admit().is_err(), "the ended session gave its place back");

    let _first = next_connection(&mut connections).await;
    let mut ended = next_connection(&mut connections).await;
    assert!(admit().is_ok());
    let (records, reason) = drain_to_end(&mut ended.subscribe().unwrap()).await;
    assert_eq!(numbers_of(&records), [0, 1, 2]);
    assert_eq!(reason, SessionEndReason::PeerClosed);
}

#[tokio::test(start_paused = true)]
async fn a_refused_stranger_keeps_its_pending_place_until_its_socket_is_closed() {
    let fixtures = Fixtures::everyone_visible();
    let admit = || fixtures.connection_limits.admit_connection(ONE_ADDRESS);
    let _others = [admit(), admit(), admit()];
    let (established, _connections) = mpsc::channel(1);
    let permit = admit().expect("the connection was closed at accept");
    let (mut script, socket) = knock(&fixtures, FIRST_STRANGER, ROOMY, established, permit);
    script.play_until_message_three().await;
    send_message_three(&mut script, &presence_intent()).await;

    assert!(!socket.is_gone() && admit().is_err());
    sleep(FIVE_SECONDS + MILLISECOND).await;
    assert!(socket.is_reset() && admit().is_ok());
}
