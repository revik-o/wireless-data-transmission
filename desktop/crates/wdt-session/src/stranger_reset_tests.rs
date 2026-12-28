use std::time::Duration;

use tokio::io::AsyncWriteExt;
use tokio::time::{Instant, sleep, sleep_until, timeout};
use wdt_protocol::Record;

use crate::conformance_tests::scripted_peer::{EVENT_LIMIT, Fixtures, ScriptedPeer, framed};
use crate::observed_transport::{ObservedSocket, observed_ends};
use crate::session_harness::*;
use crate::stranger_tests::*;
use crate::test_support::key_pair;
use crate::{ConnectionIntent, PeerStanding};

const ONE_SECOND: Duration = Duration::from_secs(1);
const FOUR_SECONDS: Duration = Duration::from_secs(4);
const FIVE_SECONDS: Duration = Duration::from_secs(5);
const MILLISECOND: Duration = Duration::from_millis(1);
const ROOMY: usize = 1 << 20;
const PEER: u8 = 1;

#[derive(Clone, Copy, Debug, PartialEq)]
enum Remote {
    Stranger,
    TrustedDuringTheSession,
    Trusted,
    RemovedDuringTheSession,
    Outgoing,
}

#[derive(Clone, Copy, Debug, PartialEq)]
enum PeerEnds {
    BeforeTheClose,
    DuringTheWait,
    Never,
}

const EVERY_END: [PeerEnds; 3] = [PeerEnds::BeforeTheClose, PeerEnds::DuringTheWait, PeerEnds::Never];

async fn open_outgoing(fixtures: &Fixtures) -> Stranger {
    let (frames, sink, peer_end, socket) = observed_ends(ROOMY);
    let session = open_initiator_over(fixtures, frames, sink, peer_end, ConnectionIntent::control()).await;
    run_ready_tasks().await;
    Stranger { session, socket }
}

async fn peer_ends(script: &mut ScriptedPeer) {
    timeout(EVENT_LIMIT, script.end.writer.shutdown())
        .await
        .expect("the peer could not close")
        .unwrap();
}

async fn assert_the_socket_closes(
    script: &mut ScriptedPeer,
    socket: &ObservedSocket,
    ends: PeerEnds,
    is_reset: bool,
    case: &str,
) {
    run_ready_tasks().await;
    let start = Instant::now();
    match ends {
        PeerEnds::BeforeTheClose => {}
        PeerEnds::DuringTheWait => {
            sleep(ONE_SECOND).await;
            assert!(!socket.is_gone(), "{case}");
            peer_ends(script).await;
            run_ready_tasks().await;
        }
        PeerEnds::Never => {
            sleep_until(start + FIVE_SECONDS - MILLISECOND).await;
            assert!(!socket.is_gone(), "{case}");
            sleep_until(start + FIVE_SECONDS + MILLISECOND).await;
        }
    }
    assert!(socket.is_gone(), "{case}");
    assert_eq!(socket.is_reset(), is_reset, "{case}");
}

#[tokio::test(start_paused = true)]
async fn only_the_session_of_a_device_that_was_unknown_at_the_responder_check_is_reset_at_its_end() {
    for remote in [
        Remote::Stranger,
        Remote::TrustedDuringTheSession,
        Remote::Trusted,
        Remote::RemovedDuringTheSession,
        Remote::Outgoing,
    ] {
        for ends in EVERY_END {
            let case = format!("{remote:?} {ends:?}");
            let fixtures = Fixtures::everyone_visible();
            let trust = || {
                let fingerprint = key_pair(PEER).fingerprint();
                fixtures
                    .trust_view
                    .set_standing(fingerprint, PeerStanding::TrustedByPairing);
            };
            if matches!(remote, Remote::Trusted | Remote::RemovedDuringTheSession) {
                trust();
            }
            let mut stranger = if remote == Remote::Outgoing {
                open_outgoing(&fixtures).await
            } else {
                accept(&fixtures, PEER).await
            };
            if remote == Remote::TrustedDuringTheSession {
                trust();
            }

            if ends == PeerEnds::BeforeTheClose {
                peer_ends(&mut stranger.session.script).await;
            }
            if remote == Remote::RemovedDuringTheSession {
                fixtures.trust_view.remove_device(key_pair(PEER).fingerprint());
            } else if ends != PeerEnds::BeforeTheClose {
                stranger.session.connection.close_gracefully();
            }

            let is_reset = matches!(remote, Remote::Stranger | Remote::TrustedDuringTheSession);
            assert_the_socket_closes(&mut stranger.session.script, &stranger.socket, ends, is_reset, &case).await;
        }
    }
}

#[tokio::test(start_paused = true)]
async fn only_the_refusal_of_a_device_that_was_unknown_at_the_responder_check_is_reset_at_its_end() {
    for is_trusted in [false, true] {
        for ends in EVERY_END {
            let case = format!("trusted: {is_trusted} {ends:?}");
            let fixtures = Fixtures::everyone_visible();
            if is_trusted {
                let fingerprint = key_pair(PEER).fingerprint();
                fixtures
                    .trust_view
                    .set_standing(fingerprint, PeerStanding::TrustedFromOffer);
            }
            let (established, _connections) = tokio::sync::mpsc::channel(1);
            let (mut script, socket) = knock(&fixtures, PEER, ROOMY, established, permit_for(&fixtures, PEER));
            script.play_until_message_three().await;
            let message_three = script.handshake_message(&presence_intent().encode().unwrap());
            script.end.write_bytes(&framed(&message_three)).await;
            script.finish_handshake();

            if ends == PeerEnds::BeforeTheClose {
                peer_ends(&mut script).await;
            }

            assert_the_socket_closes(&mut script, &socket, ends, !is_trusted, &case).await;
        }
    }
}

#[tokio::test(start_paused = true)]
async fn an_honest_stranger_that_reads_within_five_seconds_gets_its_last_record_and_then_the_end() {
    let fixtures = Fixtures::everyone_visible();
    let mut stranger = accept(&fixtures, PEER).await;
    send_record(&stranger.session, Record::Pong).await.unwrap();
    stranger.session.connection.close_gracefully();
    sleep(FOUR_SECONDS).await;

    let written = records_until_closed(&mut stranger.session).await;

    assert_eq!(written, [Record::Pong]);
    assert!(!stranger.socket.is_gone());
    peer_ends(&mut stranger.session.script).await;
    run_ready_tasks().await;
    assert!(stranger.socket.is_reset());
}
