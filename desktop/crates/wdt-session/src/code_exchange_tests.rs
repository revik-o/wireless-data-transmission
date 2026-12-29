use std::sync::{Arc, Barrier};

use wdt_crypto::{CryptoError, SasExchangeStart};
use wdt_protocol::{ControlMessage, ErrorCode, Record};

use crate::conformance_tests::scripted_peer::{DuplexEnd, Fixtures};
use crate::session_harness::{OFFER, TRANSFER, next_item};
use crate::test_support::{FakeTrustView, finished_noise_sessions, key_pair};
use crate::{
    ConnectionIntent, ConnectionPurpose, ExpectedPeer, HandshakeTimeouts, PeerStanding, SessionBinding,
    SessionConnection, SessionEndReason, SessionError, SessionInbound, SessionInboundStream,
};

const TOKEN: &str = "JBSWY3DPEHPK3PXPJBSWY3DPEE";

struct Side {
    connection: SessionConnection,
    inbound: SessionInboundStream,
}

struct Pair {
    initiator: Side,
    responder: Side,
    initiator_trust_view: Arc<FakeTrustView>,
}

impl Pair {
    async fn open(intent: ConnectionIntent) -> Self {
        let mut initiator_fixtures = Fixtures::everyone_visible();
        let mut responder_fixtures = Fixtures::everyone_visible();
        initiator_fixtures.handshake_timeouts = HandshakeTimeouts::for_a_loaded_machine();
        responder_fixtures.handshake_timeouts = HandshakeTimeouts::for_a_loaded_machine();
        initiator_fixtures
            .trust_view
            .set_standing(key_pair(2).fingerprint(), PeerStanding::TrustedByPairing);
        responder_fixtures
            .trust_view
            .set_standing(key_pair(1).fingerprint(), PeerStanding::TrustedByPairing);
        if let Some(token) = intent.pairing_token.clone() {
            responder_fixtures.trust_view.set_valid_token(token);
        }
        let (mut initiator_end, mut responder_end) = DuplexEnd::pair();
        let expected = ExpectedPeer::Fingerprint(key_pair(2).fingerprint());
        let (initiated, responded) = tokio::join!(
            initiator_fixtures.run_initiator(&mut initiator_end, expected, intent),
            responder_fixtures.run_responder(&mut responder_end),
        );
        let side = |mut connection: SessionConnection| {
            let inbound = connection.subscribe().unwrap();
            Side { connection, inbound }
        };
        Self {
            initiator: side(initiator_fixtures.start_connection(initiated.unwrap(), initiator_end)),
            responder: side(responder_fixtures.start_connection(responded.unwrap(), responder_end)),
            initiator_trust_view: initiator_fixtures.trust_view,
        }
    }

    async fn bound(request: &str) -> Self {
        let mut pair = Self::open(ConnectionIntent::control()).await;
        deliver(&mut pair.initiator, &mut pair.responder, request).await;
        pair
    }

    fn ordered(&mut self, is_initiator_first: bool) -> (&mut Side, &mut Side) {
        if is_initiator_first {
            (&mut self.initiator, &mut self.responder)
        } else {
            (&mut self.responder, &mut self.initiator)
        }
    }

    fn both(&self) -> [&Side; 2] {
        [&self.initiator, &self.responder]
    }
}

fn message(text: &str) -> ControlMessage {
    ControlMessage::decode(text.as_bytes()).unwrap()
}

fn sas_message(type_name: &str, member: &str) -> String {
    format!(r#"{{"type":"{type_name}","{member}":"{}"}}"#, "0".repeat(64))
}

fn commitment() -> String {
    sas_message("sasCommitment", "commitment")
}

fn nonce() -> String {
    sas_message("sasNonce", "initiatorNonce")
}

fn reveal() -> String {
    sas_message("sasReveal", "responderNonce")
}

const REQUEST: &str = r#"{"type":"pairingRequest"}"#;
const RESULT: &str = r#"{"type":"pairingResult","trusted":false,"failureReason":"cancelled"}"#;

async fn next_message(side: &mut Side) -> ControlMessage {
    match next_item(&mut side.inbound).await {
        Some(SessionInbound::Message(received)) => received,
        other => panic!("no message but {other:?}"),
    }
}

async fn next_message_at(side: &mut Side, other: &mut Side) -> ControlMessage {
    let other_role = other.connection.role;
    tokio::select! {
        received = next_message(side) => received,
        received = next_message(other) => panic!("{received:?} reached the {other_role:?}"),
    }
}

async fn deliver(from: &mut Side, to: &mut Side, text: &str) {
    from.connection.send_message(&message(text)).await.unwrap();
    assert_eq!(next_message_at(to, from).await, message(text));
}

async fn refuse(from: &mut Side, to: &mut Side, text: &str) {
    let record = Record::ControlMessage {
        body: text.as_bytes().to_vec(),
    };
    from.connection.send_record(record).await.unwrap();
    let answer = next_message_at(from, to).await;
    assert!(
        matches!(&answer, ControlMessage::Error(error) if error.code == ErrorCode::UnexpectedMessage),
        "{text} got {answer:?}"
    );
}

fn has_no_exchange(side: &Side) -> bool {
    matches!(side.connection.start_sas_exchange(), Err(SessionError::NoCodeExchange))
}

fn is_closed_to_an_exchange(side: &Side) -> bool {
    matches!(side.connection.start_sas_exchange(), Err(SessionError::SessionClosed))
}

#[tokio::test]
async fn each_side_gets_one_exchange_of_its_own_role_and_no_second_one() {
    let pair = Pair::bound(REQUEST).await;

    assert!(matches!(
        pair.initiator.connection.start_sas_exchange(),
        Ok(SasExchangeStart::Initiator(_))
    ));
    assert!(matches!(
        pair.responder.connection.start_sas_exchange(),
        Ok(SasExchangeStart::Responder { .. })
    ));
    for side in pair.both() {
        assert!(has_no_exchange(side));
    }
}

#[test]
fn of_two_threads_that_take_the_exchange_of_one_session_exactly_one_wins_in_1000_rounds() {
    let (noise_session, _) = finished_noise_sessions();
    let bindings: Vec<SessionBinding> = (0..1_000)
        .map(|_| {
            let binding = SessionBinding::new(None, None);
            binding.hold_exchange_seed(noise_session.sas_exchange_seed());
            binding.bind_if_unbound(&message(REQUEST)).unwrap();
            binding.note_message(&message(REQUEST));
            binding
        })
        .collect();
    let barrier = Barrier::new(2);
    let take_each = || {
        barrier.wait();
        bindings
            .iter()
            .map(|binding| binding.take_exchange_seed().is_some())
            .collect::<Vec<_>>()
    };

    let (first, second) = std::thread::scope(|scope| {
        let other = scope.spawn(take_each);
        (take_each(), other.join().unwrap())
    });

    for (round, (is_first, is_second)) in first.iter().zip(&second).enumerate() {
        assert!(is_first != is_second, "round {round}");
    }
}

#[tokio::test]
async fn a_start_whose_generator_fails_uses_the_exchange_up_and_closes_the_session() {
    let mut pair = Pair::bound(REQUEST).await;
    for side in pair.both() {
        let failed = side
            .connection
            .start_sas_exchange_with(|_| Err(CryptoError::RandomGeneratorFailed));

        assert!(matches!(
            failed,
            Err(SessionError::Crypto(CryptoError::RandomGeneratorFailed))
        ));
        assert!(is_closed_to_an_exchange(side));
    }
    assert_eq!(
        next_item(&mut pair.initiator.inbound).await,
        Some(SessionInbound::Ended(SessionEndReason::ClosedLocally))
    );
}

#[tokio::test]
async fn no_exchange_starts_on_an_unbound_session_or_one_that_either_side_has_closed() {
    let pair = Pair::open(ConnectionIntent::control()).await;
    assert!(has_no_exchange(&pair.initiator));
    assert!(has_no_exchange(&pair.responder));

    for is_closed_by_the_initiator in [true, false] {
        let mut pair = Pair::bound(REQUEST).await;
        let (closing, other) = pair.ordered(is_closed_by_the_initiator);
        closing.connection.close_gracefully();
        assert!(is_closed_to_an_exchange(closing));

        assert!(matches!(
            next_item(&mut other.inbound).await,
            Some(SessionInbound::Ended(_))
        ));
        assert!(is_closed_to_an_exchange(other));
    }
}

#[tokio::test]
async fn after_a_pairing_result_sent_or_received_no_exchange_starts_and_none_of_its_messages_counts() {
    for is_result_of_the_initiator in [true, false] {
        let mut pair = Pair::bound(REQUEST).await;
        let (sender, receiver) = pair.ordered(is_result_of_the_initiator);
        deliver(sender, receiver, RESULT).await;

        assert!(has_no_exchange(sender));
        assert!(has_no_exchange(receiver));
        refuse(&mut pair.responder, &mut pair.initiator, &commitment()).await;
        refuse(&mut pair.initiator, &mut pair.responder, &nonce()).await;
    }
}

#[tokio::test]
async fn an_offer_allows_one_exchange_until_the_decision() {
    let decision = format!(
        r#"{{"type":"transferDecision","transferIdentifier":"{TRANSFER}","decision":"accepted","trustSender":false,"maximumParallelStreams":1}}"#
    );
    let mut pair = Pair::bound(OFFER).await;
    deliver(&mut pair.responder, &mut pair.initiator, &commitment()).await;
    deliver(&mut pair.responder, &mut pair.initiator, &decision).await;

    for side in pair.both() {
        assert!(has_no_exchange(side));
    }
    refuse(&mut pair.initiator, &mut pair.responder, &nonce()).await;
    refuse(&mut pair.responder, &mut pair.initiator, &reveal()).await;
}

#[tokio::test]
async fn each_message_of_the_exchange_counts_only_after_its_predecessor_and_only_once() {
    let mut pair = Pair::bound(REQUEST).await;
    refuse(&mut pair.responder, &mut pair.initiator, &reveal()).await;
    refuse(&mut pair.initiator, &mut pair.responder, &nonce()).await;

    deliver(&mut pair.responder, &mut pair.initiator, &commitment()).await;
    refuse(&mut pair.responder, &mut pair.initiator, &commitment()).await;
    refuse(&mut pair.responder, &mut pair.initiator, &reveal()).await;

    deliver(&mut pair.initiator, &mut pair.responder, &nonce()).await;
    refuse(&mut pair.initiator, &mut pair.responder, &nonce()).await;

    deliver(&mut pair.responder, &mut pair.initiator, &reveal()).await;
    refuse(&mut pair.responder, &mut pair.initiator, &reveal()).await;
}

#[tokio::test]
async fn qr_pairing_has_no_exchange_on_either_side() {
    let request = format!(r#"{{"type":"pairingRequest","pairingToken":"{TOKEN}"}}"#);
    let token_intent =
        ConnectionIntent::decode(format!(r#"{{"connectionPurpose":"control","pairingToken":"{TOKEN}"}}"#).as_bytes())
            .unwrap();
    for intent in [ConnectionIntent::control(), token_intent] {
        let mut pair = Pair::open(intent).await;
        deliver(&mut pair.initiator, &mut pair.responder, &request).await;

        for side in pair.both() {
            assert!(has_no_exchange(side));
        }
        refuse(&mut pair.responder, &mut pair.initiator, &commitment()).await;
        refuse(&mut pair.initiator, &mut pair.responder, &nonce()).await;
    }
}

#[tokio::test]
async fn a_presence_or_transfer_data_session_has_no_exchange() {
    let purposes = [
        r#"{"connectionPurpose":"presence"}"#.to_owned(),
        format!(r#"{{"connectionPurpose":"transferData","transferIdentifier":"{TRANSFER}","streamIndex":1}}"#),
    ];
    for payload in purposes {
        let intent = ConnectionIntent::decode(payload.as_bytes()).unwrap();
        let is_presence = intent.connection_purpose == ConnectionPurpose::Presence;
        let mut initiator_fixtures = Fixtures::everyone_visible();
        initiator_fixtures.handshake_timeouts = HandshakeTimeouts::for_a_loaded_machine();
        initiator_fixtures
            .trust_view
            .set_standing(key_pair(2).fingerprint(), PeerStanding::TrustedByPairing);
        let mut responder_fixtures = Fixtures::everyone_visible();
        responder_fixtures.handshake_timeouts = HandshakeTimeouts::for_a_loaded_machine();
        responder_fixtures
            .trust_view
            .set_standing(key_pair(1).fingerprint(), PeerStanding::TrustedByPairing);
        responder_fixtures.trust_view.accept_transfer(key_pair(1).fingerprint());
        let (mut initiator_end, mut responder_end) = DuplexEnd::pair();
        let expected = ExpectedPeer::Fingerprint(key_pair(2).fingerprint());
        let (initiated, responded) = tokio::join!(
            initiator_fixtures.run_initiator(&mut initiator_end, expected, intent),
            responder_fixtures.run_responder(&mut responder_end),
        );
        for (fixtures, established, end) in [
            (&initiator_fixtures, initiated, initiator_end),
            (&responder_fixtures, responded, responder_end),
        ] {
            let connection = fixtures.start_connection(established.unwrap(), end);
            connection.send_message(&message(REQUEST)).await.unwrap();

            assert!(
                matches!(connection.start_sas_exchange(), Err(SessionError::NoCodeExchange)),
                "presence: {is_presence}"
            );
        }
    }
}

#[tokio::test]
async fn no_exchange_starts_once_the_trust_of_the_session_is_lost_and_before_the_session_has_closed() {
    let pair = Pair::bound(REQUEST).await;

    pair.initiator_trust_view.reset_identity();

    assert!(is_closed_to_an_exchange(&pair.initiator));
}

#[tokio::test]
async fn no_exchange_starts_after_an_own_pairing_request_that_bound_nothing() {
    let pair = Pair::open(ConnectionIntent::control()).await;

    pair.responder.connection.send_message(&message(REQUEST)).await.unwrap();

    assert!(has_no_exchange(&pair.responder));
}

#[tokio::test]
async fn a_control_message_sent_as_a_record_binds_the_session_like_one_sent_as_a_message() {
    let pair = Pair::open(ConnectionIntent::control()).await;
    let record = Record::ControlMessage {
        body: REQUEST.as_bytes().to_vec(),
    };

    pair.initiator.connection.send_record(record).await.unwrap();

    assert!(pair.initiator.connection.start_sas_exchange().is_ok());
}
