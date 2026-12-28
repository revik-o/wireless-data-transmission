use std::sync::Arc;
use std::time::Duration;

use tokio::io::AsyncWriteExt;
use tokio::sync::mpsc;
use tokio::time::{Instant, sleep, sleep_until};

use crate::conformance_tests::scripted_peer::{Fixtures, framed};
use crate::observed_transport::{Acknowledgement, ObservedSocket, observed_ends};
use crate::session_harness::*;
use crate::stranger_tests::*;
use crate::test_support::key_pair;
use crate::{ConnectionIntent, PeerStanding};

const FIVE_SECONDS: Duration = Duration::from_secs(5);
const TWO_SECONDS: Duration = Duration::from_secs(2);
const ONE_SECOND: Duration = Duration::from_secs(1);
const CHECK_INTERVAL: Duration = Duration::from_millis(20);
const MILLISECOND: Duration = Duration::from_millis(1);
const ROOMY: usize = 1 << 20;
const STRANGER: u8 = 10;

#[derive(Clone, Copy, Debug, PartialEq)]
enum Connection {
    Session,
    Refused,
}

#[derive(Clone, Copy, Debug, PartialEq)]
enum Answer {
    AtOnce,
    AfterTwoSeconds,
    Never,
    Failing,
}

impl Answer {
    fn given_from(self, start: Instant) -> Acknowledgement {
        match self {
            Self::AtOnce => Acknowledgement::Immediately,
            Self::AfterTwoSeconds => Acknowledgement::From(start + TWO_SECONDS),
            Self::Never => Acknowledgement::Never,
            Self::Failing => Acknowledgement::Failing,
        }
    }
}

struct Closing {
    start: Instant,
    socket: Arc<ObservedSocket>,
    stranger: Option<Stranger>,
    refused: Option<Refused>,
}

impl Closing {
    async fn peer_ends(&mut self) {
        let script = match (&mut self.stranger, &mut self.refused) {
            (Some(stranger), _) => &mut stranger.session.script,
            (_, Some(refused)) => &mut refused.script,
            _ => return,
        };
        script.end.writer.shutdown().await.unwrap();
        run_ready_tasks().await;
    }
}

async fn start_closing(fixtures: &Fixtures, connection: Connection, answer: Answer, peer_ends_before: bool) -> Closing {
    let closing = match connection {
        Connection::Session => {
            let mut stranger = accept(fixtures, STRANGER).await;
            let start = Instant::now();
            stranger.socket.set_acknowledgement(answer.given_from(start));
            if peer_ends_before {
                stranger.session.script.end.writer.shutdown().await.unwrap();
            } else {
                stranger.session.connection.close_gracefully();
            }
            Closing {
                start,
                socket: Arc::clone(&stranger.socket),
                stranger: Some(stranger),
                refused: None,
            }
        }
        Connection::Refused => {
            let (established, _connections) = mpsc::channel(1);
            let permit = permit_for(fixtures, STRANGER);
            let (mut script, socket) = knock(fixtures, STRANGER, ROOMY, established, permit);
            script.play_until_message_three().await;
            let start = Instant::now();
            socket.set_acknowledgement(answer.given_from(start));
            let message_three = script.handshake_message(&presence_intent().encode().unwrap());
            script.end.write_bytes(&framed(&message_three)).await;
            script.finish_handshake();
            if peer_ends_before {
                script.end.writer.shutdown().await.unwrap();
            }
            Closing {
                start,
                socket: Arc::clone(&socket),
                stranger: None,
                refused: Some(Refused { script, socket }),
            }
        }
    };
    run_ready_tasks().await;
    closing
}

#[tokio::test(start_paused = true)]
async fn the_direction_of_a_stranger_ends_only_on_a_yes_within_one_limit_of_five_seconds() {
    for connection in [Connection::Session, Connection::Refused] {
        for answer in [Answer::AtOnce, Answer::AfterTwoSeconds, Answer::Never, Answer::Failing] {
            let case = format!("{connection:?} {answer:?}");
            let fixtures = Fixtures::everyone_visible();
            let closing = start_closing(&fixtures, connection, answer, false).await;
            let (start, socket) = (closing.start, Arc::clone(&closing.socket));
            assert!(socket.is_prepared_for_a_stranger(), "{case}");
            assert!(socket.is_reset_asked() && !socket.is_gone(), "{case}");
            match answer {
                Answer::AtOnce => {
                    assert_eq!(socket.direction_ended_at(), Some(start), "{case}");
                    assert_eq!(socket.questions(), 1, "{case}");
                }
                Answer::AfterTwoSeconds => {
                    sleep_until(start + TWO_SECONDS - MILLISECOND).await;
                    assert_eq!(socket.direction_ended_at(), None, "{case}");
                    sleep_until(start + TWO_SECONDS + CHECK_INTERVAL).await;
                    let ended = socket.direction_ended_at().unwrap() - start;
                    assert!(ended >= TWO_SECONDS && ended <= TWO_SECONDS + CHECK_INTERVAL, "{case}");
                }
                Answer::Never | Answer::Failing => {}
            }
            sleep_until(start + FIVE_SECONDS - MILLISECOND).await;
            assert!(!socket.is_gone(), "{case}");
            if matches!(answer, Answer::Never | Answer::Failing) {
                assert!(
                    (249..=251).contains(&socket.questions()),
                    "{case}: {}",
                    socket.questions()
                );
            }

            sleep_until(start + FIVE_SECONDS + MILLISECOND).await;

            assert!(socket.is_reset(), "{case}");
            let is_ended = matches!(answer, Answer::AtOnce | Answer::AfterTwoSeconds);
            assert_eq!(socket.direction_ended_at().is_some(), is_ended, "{case}");
        }
    }
}

#[tokio::test(start_paused = true)]
async fn the_limit_of_five_seconds_starts_when_a_slow_last_write_has_ended() {
    const HELD_BACK: Duration = Duration::from_secs(3);
    for connection in [Connection::Session, Connection::Refused] {
        let case = format!("{connection:?}");
        let fixtures = Fixtures::everyone_visible();
        let start = Instant::now();
        let (socket, stranger, refused) = match connection {
            Connection::Session => {
                let mut stranger = accept_over(&fixtures, STRANGER, SMALL_SOCKET_BYTES).await;
                stranger.socket.set_acknowledgement(Acknowledgement::Never);
                queue_segments(&stranger.session, 3).await;
                stranger.session.connection.close_gracefully();
                sleep_until(start + HELD_BACK).await;
                assert_eq!(
                    stranger.socket.questions(),
                    0,
                    "{case}: the last write was not held back"
                );
                for _ in 0..3 {
                    stranger.session.script.read_record().await;
                }
                (Arc::clone(&stranger.socket), Some(stranger), None)
            }
            Connection::Refused => {
                let mut refused = refuse(&fixtures, STRANGER, SMALLER_THAN_AN_ERROR).await;
                refused.socket.set_acknowledgement(Acknowledgement::Never);
                sleep_until(start + HELD_BACK).await;
                assert_eq!(
                    refused.socket.questions(),
                    0,
                    "{case}: the last write was not held back"
                );
                refused.script.read_record().await;
                (Arc::clone(&refused.socket), None, Some(refused))
            }
        };
        run_ready_tasks().await;
        assert!(socket.questions() > 0, "{case}: the write has not ended");

        sleep_until(start + HELD_BACK + FIVE_SECONDS - MILLISECOND).await;
        assert!(!socket.is_gone(), "{case}");
        sleep_until(start + HELD_BACK + FIVE_SECONDS + MILLISECOND).await;

        assert!(socket.is_reset(), "{case}");
        assert_eq!(socket.direction_ended_at(), None, "{case}");
        drop((stranger, refused));
    }
}

#[tokio::test(start_paused = true)]
async fn a_stranger_that_ends_its_direction_first_is_reset_without_an_end_of_ours() {
    for connection in [Connection::Session, Connection::Refused] {
        for is_before_the_close in [true, false] {
            let case = format!("{connection:?}, before the close: {is_before_the_close}");
            let fixtures = Fixtures::everyone_visible();
            let answer = if is_before_the_close {
                Answer::AtOnce
            } else {
                Answer::Never
            };
            let mut closing = start_closing(&fixtures, connection, answer, is_before_the_close).await;

            if !is_before_the_close {
                sleep(ONE_SECOND).await;
                assert!(!closing.socket.is_gone(), "{case}");
                closing.peer_ends().await;
            }

            assert!(closing.socket.is_reset(), "{case}");
            assert_eq!(closing.socket.direction_ended_at(), None, "{case}");
        }
    }
}

#[tokio::test(start_paused = true)]
async fn an_abort_ends_the_wait_for_the_acknowledgement_at_once() {
    let fixtures = Fixtures::everyone_visible();
    let closing = start_closing(&fixtures, Connection::Session, Answer::Never, false).await;
    sleep(ONE_SECOND).await;
    let stranger = closing.stranger.as_ref().unwrap();

    stranger.session.connection.abort();
    run_ready_tasks().await;

    assert!(closing.socket.is_reset());
    assert_eq!(closing.socket.direction_ended_at(), None);
}

#[tokio::test(start_paused = true)]
async fn the_ninth_closing_stranger_cuts_the_wait_of_the_first_for_its_acknowledgement() {
    let fixtures = Fixtures::everyone_visible();
    let start = Instant::now();
    let mut strangers = Vec::new();
    for seed in STRANGER..STRANGER + 9 {
        let mut stranger = accept(&fixtures, seed).await;
        stranger.socket.set_acknowledgement(Acknowledgement::Never);
        stranger.session.connection.close_gracefully();
        run_ready_tasks().await;
        drain_to_end(&mut stranger.session.inbound).await;
        strangers.push(stranger);
    }

    assert_eq!(Instant::now(), start, "time passed");
    assert!(strangers[0].socket.is_reset());
    assert!(strangers[1..].iter().all(|stranger| !stranger.socket.is_gone()));
    assert!(
        strangers
            .iter()
            .all(|stranger| stranger.socket.direction_ended_at().is_none())
    );
}

#[tokio::test(start_paused = true)]
async fn a_trusted_device_and_our_own_connections_end_their_direction_without_a_question() {
    let fixtures = Fixtures::everyone_visible();
    fixtures
        .trust_view
        .set_standing(key_pair(STRANGER).fingerprint(), PeerStanding::TrustedByPairing);
    let trusted = accept(&fixtures, STRANGER).await;
    let (frames, sink, peer_end, outgoing_socket) = observed_ends(ROOMY);
    let outgoing = open_initiator_over(&fixtures, frames, sink, peer_end, ConnectionIntent::control()).await;
    let start = Instant::now();
    for (connection, socket) in [
        (&trusted.session.connection, &trusted.socket),
        (&outgoing.connection, &outgoing_socket),
    ] {
        socket.set_acknowledgement(Acknowledgement::Never);

        connection.close_gracefully();
        run_ready_tasks().await;

        assert_eq!(socket.direction_ended_at(), Some(start));
        assert_eq!(socket.questions(), 0);
        assert!(!socket.is_prepared_for_a_stranger() && !socket.is_reset_asked());
    }
}
