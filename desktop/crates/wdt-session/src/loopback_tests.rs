use std::collections::HashSet;
use std::io::ErrorKind;
use std::net::{Ipv4Addr, SocketAddrV4};
use std::sync::Arc;
use std::time::Duration;

use futures::StreamExt;
use tokio::io::AsyncReadExt;
use tokio::net::TcpStream;
use tokio::sync::{mpsc, watch};
use tokio::time::{advance, timeout};
use wdt_crypto::{SasCode, SasCommitmentValue, SasExchangeStart, SasNonceValue};
use wdt_protocol::{
    ControlMessage, DataSegment, ErrorCode, PairingRequest, PresenceVisibility, Record, SasCommitment, SasNonce,
    SasReveal, SasValue, UuidIdentifier,
};

use crate::conformance_tests::scripted_peer::{DuplexEnd, Fixtures, InitiatorScript, ScriptedPeer};
use crate::tcp_sink::TcpSink;
use crate::test_support::{FakeInterfaceSource, FakeTrustView, finished_sessions, key_pair, sample_device_hello};
use crate::{
    CloseMode, CloseSignal, ConnectionIntent, ConnectionPurpose, ExpectedPeer, HandshakeFailureKind, HandshakeTimeouts,
    LocalTrustView, PeerStanding, RunningSessionListener, SessionActivity, SessionBinding, SessionClosedTrace,
    SessionConnection, SessionConnector, SessionEndReason, SessionError, SessionInbound, SessionInboundStream,
    SessionListener, SessionPhase, SessionPhaseChanged, SessionStanding, SessionWriter, TransportFailure,
};

const TCP_WAIT: Duration = Duration::from_secs(120);
const PRESENCE_STATUS: &str = r#"{"type":"presenceStatus","visibility":"everyone"}"#;
const TRANSFER: &str = "6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b";
const DUPLEX_CAPACITY_BYTES: usize = 512;
const PONG_FRAME_BYTES: usize = 2 + 1 + 16;

fn presence_intent() -> ConnectionIntent {
    ConnectionIntent::builder()
        .connection_purpose(ConnectionPurpose::Presence)
        .build()
}

fn trusted_view() -> Arc<FakeTrustView> {
    let view = FakeTrustView::arc();
    view.set_standing(key_pair(1).fingerprint(), PeerStanding::TrustedByPairing);
    view.set_standing(key_pair(2).fingerprint(), PeerStanding::TrustedByPairing);
    view
}

fn control_record(text: &str) -> Record {
    Record::ControlMessage {
        body: text.as_bytes().to_vec(),
    }
}

async fn next_inbound(stream: &mut SessionInboundStream) -> SessionInbound {
    timeout(Duration::from_secs(10), stream.next()).await.unwrap().unwrap()
}

async fn next_inbound_over_tcp(stream: &mut SessionInboundStream) -> SessionInbound {
    timeout(TCP_WAIT, stream.next()).await.unwrap().unwrap()
}

async fn responder_against_script(
    view: Arc<FakeTrustView>,
    intent: &ConnectionIntent,
) -> (SessionConnection, SessionInboundStream, ScriptedPeer) {
    responder_against_script_over(DuplexEnd::pair(), view, intent).await
}

async fn responder_against_script_over(
    ends: (DuplexEnd, DuplexEnd),
    view: Arc<FakeTrustView>,
    intent: &ConnectionIntent,
) -> (SessionConnection, SessionInboundStream, ScriptedPeer) {
    let fixtures = Fixtures::with_view(view);
    let payload = intent.encode().unwrap();
    let script = InitiatorScript::builder().intent_payload(&payload).build();
    let run = fixtures
        .run_responder_against_script_over(ends, &key_pair(1), &script)
        .await;
    let mut connection = fixtures.start_connection(run.outcome.unwrap(), run.device);
    let inbound = connection.subscribe().unwrap();
    tokio::task::yield_now().await;
    (connection, inbound, run.script)
}

async fn send_from_script(script: &mut ScriptedPeer, record: &Record) {
    let frame = script.seal_frame(record);
    script.end.write_bytes(&frame).await;
}

async fn connected_pair(
    initiator_view: Arc<FakeTrustView>,
    responder_view: Arc<FakeTrustView>,
    intent: ConnectionIntent,
) -> (SessionConnection, SessionConnection) {
    let initiator_fixtures = Fixtures::with_view(initiator_view);
    let responder_fixtures = Fixtures::with_view(responder_view);
    let (mut initiator_end, mut responder_end) = DuplexEnd::pair();
    let expected = ExpectedPeer::Fingerprint(key_pair(2).fingerprint());
    let (initiated, responded) = tokio::join!(
        initiator_fixtures.run_initiator(&mut initiator_end, expected, intent),
        responder_fixtures.run_responder(&mut responder_end),
    );
    (
        initiator_fixtures.start_connection(initiated.unwrap(), initiator_end),
        responder_fixtures.start_connection(responded.unwrap(), responder_end),
    )
}

#[tokio::test(start_paused = true)]
async fn trusted_devices_exchange_a_presence_message_and_both_learn_the_other_fingerprint() {
    let (initiator, mut responder) = connected_pair(trusted_view(), trusted_view(), presence_intent()).await;
    let mut inbound = responder.subscribe().unwrap();

    initiator.send_record(control_record(PRESENCE_STATUS)).await.unwrap();

    assert!(matches!(
        next_inbound(&mut inbound).await,
        SessionInbound::Message(ControlMessage::PresenceStatus(_))
    ));
    assert_eq!(responder.remote_fingerprint, key_pair(1).fingerprint());
    assert_eq!(initiator.remote_fingerprint, key_pair(2).fingerprint());
}

#[tokio::test(start_paused = true)]
async fn an_idle_session_pings_after_30_seconds_and_a_transferring_one_after_15() {
    let (connection, _inbound, mut script) = responder_against_script(trusted_view(), &presence_intent()).await;

    advance(Duration::from_secs(29)).await;
    assert!(timeout(Duration::ZERO, script.read_record()).await.is_err());
    advance(Duration::from_secs(2)).await;
    assert_eq!(script.read_record().await, Record::Ping);

    connection.set_activity(SessionActivity::Transferring);
    advance(Duration::from_secs(14)).await;
    assert!(timeout(Duration::ZERO, script.read_record()).await.is_err());
    advance(Duration::from_secs(2)).await;
    assert_eq!(script.read_record().await, Record::Ping);
}

#[tokio::test(start_paused = true)]
async fn a_ping_from_the_peer_is_answered_with_a_pong() {
    let (_connection, _inbound, mut script) = responder_against_script(trusted_view(), &presence_intent()).await;

    send_from_script(&mut script, &Record::Ping).await;

    assert_eq!(script.read_record().await, Record::Pong);
}

#[tokio::test(start_paused = true)]
async fn a_silent_peer_ends_an_idle_session_at_120_seconds_and_a_transferring_one_at_60() {
    let (_connection, mut inbound, _script) = responder_against_script(trusted_view(), &presence_intent()).await;
    advance(Duration::from_secs(119)).await;
    assert!(timeout(Duration::ZERO, inbound.next()).await.is_err());
    advance(Duration::from_secs(2)).await;
    assert_eq!(
        next_inbound(&mut inbound).await,
        SessionInbound::Ended(SessionEndReason::Failed(TransportFailure::SilenceTimeout))
    );

    let (connection, mut inbound, _script) = responder_against_script(trusted_view(), &presence_intent()).await;
    connection.set_activity(SessionActivity::Transferring);
    advance(Duration::from_secs(61)).await;
    assert_eq!(
        next_inbound(&mut inbound).await,
        SessionInbound::Ended(SessionEndReason::Failed(TransportFailure::SilenceTimeout))
    );
}

#[tokio::test(start_paused = true)]
async fn an_unknown_control_session_that_binds_nothing_is_closed_at_ten_seconds() {
    let view = FakeTrustView::arc();
    view.set_visibility(PresenceVisibility::Everyone);
    let (_connection, mut inbound, mut script) = responder_against_script(view, &ConnectionIntent::control()).await;

    advance(Duration::from_secs(9)).await;
    send_from_script(&mut script, &Record::Ping).await;
    assert!(timeout(Duration::ZERO, inbound.next()).await.is_err());
    advance(Duration::from_secs(2)).await;

    assert_eq!(
        next_inbound(&mut inbound).await,
        SessionInbound::Ended(SessionEndReason::BindingDeadlineMissed)
    );
}

#[tokio::test(start_paused = true)]
async fn a_data_segment_on_a_presence_session_and_an_undecryptable_frame_are_protocol_violations() {
    let segment = DataSegment::builder()
        .entry_index(0)
        .chunk_index(0)
        .segment_offset(0)
        .payload(vec![1])
        .build();
    let (_connection, mut inbound, mut script) = responder_against_script(trusted_view(), &presence_intent()).await;
    send_from_script(&mut script, &Record::DataSegment(segment)).await;
    assert_eq!(
        next_inbound(&mut inbound).await,
        SessionInbound::Ended(SessionEndReason::Failed(TransportFailure::ProtocolViolation))
    );

    let (_connection, mut inbound, mut script) = responder_against_script(trusted_view(), &presence_intent()).await;
    script
        .end
        .write_bytes(&crate::conformance_tests::scripted_peer::framed(&[7; 40]))
        .await;
    assert_eq!(
        next_inbound(&mut inbound).await,
        SessionInbound::Ended(SessionEndReason::Failed(TransportFailure::ProtocolViolation))
    );
}

#[tokio::test(start_paused = true)]
async fn an_unknown_message_type_is_answered_and_the_session_continues() {
    let (_connection, _inbound, mut script) = responder_against_script(trusted_view(), &presence_intent()).await;

    send_from_script(&mut script, &control_record(r#"{"type":"futureMessage"}"#)).await;
    send_from_script(
        &mut script,
        &control_record(r#"{"type":"transferContinue","transferIdentifier":"6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b"}"#),
    )
    .await;
    send_from_script(&mut script, &Record::Ping).await;

    let codes: Vec<ErrorCode> = {
        let mut codes = Vec::new();
        for _ in 0..2 {
            let Record::ControlMessage { body } = script.read_record().await else {
                panic!("not control")
            };
            let ControlMessage::Error(error) = ControlMessage::decode(&body).unwrap() else {
                panic!("not error")
            };
            codes.push(error.code);
        }
        codes
    };
    assert_eq!(codes, [ErrorCode::UnsupportedMessageType, ErrorCode::UnexpectedMessage]);
    assert_eq!(script.read_record().await, Record::Pong);
}

#[tokio::test(start_paused = true)]
async fn a_malformed_message_of_the_bound_transfer_fails_that_transfer_and_others_get_a_session_error() {
    let (_connection, mut inbound, mut script) =
        responder_against_script(trusted_view(), &ConnectionIntent::control()).await;
    let cancel = format!(r#"{{"type":"transferCancel","transferIdentifier":"{TRANSFER}","reason":"userRequested"}}"#);
    send_from_script(&mut script, &control_record(&cancel)).await;
    assert!(matches!(
        next_inbound(&mut inbound).await,
        SessionInbound::Message(ControlMessage::TransferCancel(_))
    ));

    let malformed = format!(r#"{{"type":"transferContinue","transferIdentifier":"{TRANSFER}","extra":null}}"#);
    send_from_script(&mut script, &control_record(&malformed)).await;
    send_from_script(
        &mut script,
        &control_record(r#"{"type":"pairingResult","trusted":"yes"}"#),
    )
    .await;

    assert!(matches!(
        next_inbound(&mut inbound).await,
        SessionInbound::MalformedTransferMessage(_)
    ));
    let mut answers = Vec::new();
    for _ in 0..2 {
        let Record::ControlMessage { body } = script.read_record().await else {
            panic!("not control")
        };
        let ControlMessage::Error(error) = ControlMessage::decode(&body).unwrap() else {
            panic!("not error")
        };
        answers.push((error.code, error.transfer_identifier.is_some()));
    }
    assert_eq!(
        answers,
        [
            (ErrorCode::MalformedMessage, true),
            (ErrorCode::MalformedMessage, false)
        ]
    );
}

fn lexically_bad_and_broken_errors() -> Vec<(String, Option<&'static str>)> {
    let identified = format!(r#""transferIdentifier":"{TRANSFER}""#);
    let error = |members: String| format!(r#"{{"type":"error","code":"cancelled",{members}}}"#);
    vec![
        (error(format!(r#"{identified},"detail":"\ud800""#)), Some(TRANSFER)),
        (error(format!(r#"{identified},"unrelated":1e999"#)), Some(TRANSFER)),
        (
            error(format!(r#"{identified},"unrelated":{{"a":null}}"#)),
            Some(TRANSFER),
        ),
        (error(format!(r#"{identified},"det\ud800ail":"x""#)), Some(TRANSFER)),
        (error(format!(r#"{identified},"code":"cancelled""#)), Some(TRANSFER)),
        (error(format!("{identified},{identified}")), None),
        (error(r#""transferIdentifier":"not-an-identifier""#.to_owned()), None),
        (error(r#""transferIdentifier":5"#.to_owned()), None),
        (error(r#""transferIdentifier":"\ud800""#.to_owned()), None),
        (
            format!(r#"{{"\u0074ype":"\u0065rror","code":"noSuchCode",{identified}}}"#),
            Some(TRANSFER),
        ),
    ]
}

#[tokio::test(start_paused = true)]
async fn a_bad_error_is_delivered_as_internal_error_and_never_answered() {
    let cancel = format!(r#"{{"type":"transferCancel","transferIdentifier":"{TRANSFER}","reason":"userRequested"}}"#);
    for is_bound_to_the_transfer in [false, true] {
        for (text, identifier) in lexically_bad_and_broken_errors() {
            let (_connection, mut inbound, mut script) =
                responder_against_script(trusted_view(), &ConnectionIntent::control()).await;
            if is_bound_to_the_transfer {
                send_from_script(&mut script, &control_record(&cancel)).await;
                next_inbound(&mut inbound).await;
            }

            send_from_script(&mut script, &control_record(&text)).await;
            send_from_script(&mut script, &Record::Ping).await;

            assert_eq!(script.read_record().await, Record::Pong, "{text}");
            let SessionInbound::Message(ControlMessage::Error(error)) = next_inbound(&mut inbound).await else {
                panic!("not an error: {text}");
            };
            assert_eq!(error.code, ErrorCode::InternalError, "{text}");
            assert_eq!(
                error.transfer_identifier.as_ref().map(UuidIdentifier::as_text),
                identifier,
                "{text}"
            );
        }
    }
}

#[tokio::test(start_paused = true)]
async fn a_message_that_only_another_parser_would_reject_still_fails_the_bound_transfer() {
    for fault in [r#""extra":1e999"#, r#""extra":"\ud800""#, r#""ex\ud800tra":1"#] {
        let (_connection, mut inbound, mut script) =
            responder_against_script(trusted_view(), &ConnectionIntent::control()).await;
        let cancel =
            format!(r#"{{"type":"transferCancel","transferIdentifier":"{TRANSFER}","reason":"userRequested"}}"#);
        send_from_script(&mut script, &control_record(&cancel)).await;
        next_inbound(&mut inbound).await;

        let malformed = format!(r#"{{"type":"transferContinue","transferIdentifier":"{TRANSFER}",{fault}}}"#);
        send_from_script(&mut script, &control_record(&malformed)).await;

        assert_eq!(
            next_inbound(&mut inbound).await,
            SessionInbound::MalformedTransferMessage(UuidIdentifier::new(TRANSFER.to_owned()).unwrap()),
            "{fault}"
        );
        let Record::ControlMessage { body } = script.read_record().await else {
            panic!("not control")
        };
        let ControlMessage::Error(error) = ControlMessage::decode(&body).unwrap() else {
            panic!("not error")
        };
        assert_eq!(error.code, ErrorCode::MalformedMessage, "{fault}");
        assert!(error.transfer_identifier.is_some(), "{fault}");
    }
}

#[tokio::test(start_paused = true)]
async fn a_malformed_message_that_names_another_transfer_than_the_bound_one_fails_no_transfer() {
    const OTHER_TRANSFER: &str = "7f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b";
    let (_connection, mut inbound, mut script) =
        responder_against_script(trusted_view(), &ConnectionIntent::control()).await;
    let cancel = format!(r#"{{"type":"transferCancel","transferIdentifier":"{TRANSFER}","reason":"userRequested"}}"#);
    send_from_script(&mut script, &control_record(&cancel)).await;
    next_inbound(&mut inbound).await;

    let malformed = format!(r#"{{"type":"transferContinue","transferIdentifier":"{OTHER_TRANSFER}","extra":null}}"#);
    send_from_script(&mut script, &control_record(&malformed)).await;
    send_from_script(&mut script, &control_record(&cancel)).await;
    send_from_script(&mut script, &Record::Ping).await;

    let Record::ControlMessage { body } = script.read_record().await else {
        panic!("not control")
    };
    let ControlMessage::Error(error) = ControlMessage::decode(&body).unwrap() else {
        panic!("not error")
    };
    assert_eq!(error.code, ErrorCode::MalformedMessage);
    assert_eq!(error.transfer_identifier, None);
    assert_eq!(script.read_record().await, Record::Pong);
    assert!(matches!(
        next_inbound(&mut inbound).await,
        SessionInbound::Message(ControlMessage::TransferCancel(_))
    ));
}

#[tokio::test(start_paused = true)]
async fn removing_a_trusted_device_ends_its_session_with_untrusted_peer_as_the_last_record() {
    let responder_view = trusted_view();
    let (initiator, responder) = connected_pair(trusted_view(), Arc::clone(&responder_view), presence_intent()).await;
    let (mut initiator, mut responder) = (initiator, responder);
    let mut from_responder = initiator.subscribe().unwrap();
    let mut on_responder = responder.subscribe().unwrap();

    responder_view.remove_device(key_pair(1).fingerprint());

    assert_eq!(
        next_inbound(&mut on_responder).await,
        SessionInbound::Ended(SessionEndReason::RefusedLocally(ErrorCode::UntrustedPeer))
    );
    let SessionInbound::Message(ControlMessage::Error(error)) = next_inbound(&mut from_responder).await else {
        panic!("the last record is not an error");
    };
    assert_eq!(error.code, ErrorCode::UntrustedPeer);
    assert_eq!(
        next_inbound(&mut from_responder).await,
        SessionInbound::Ended(SessionEndReason::PeerClosed)
    );
}

#[tokio::test(start_paused = true)]
async fn a_message_after_the_trust_was_removed_is_never_processed() {
    let responder_view = trusted_view();
    let (initiator, mut responder) =
        connected_pair(trusted_view(), Arc::clone(&responder_view), presence_intent()).await;
    let mut on_responder = responder.subscribe().unwrap();

    responder_view.set_standing(key_pair(1).fingerprint(), PeerStanding::Unknown);
    initiator.send_record(control_record(PRESENCE_STATUS)).await.unwrap();

    assert_eq!(
        next_inbound(&mut on_responder).await,
        SessionInbound::Ended(SessionEndReason::RefusedLocally(ErrorCode::UntrustedPeer))
    );
}

fn free_loopback_port() -> u16 {
    let probe = std::net::TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).unwrap();
    probe.local_addr().unwrap().port()
}

fn tcp_fixtures(view: &Arc<FakeTrustView>, port: u16) -> (SessionConnector, SessionListener) {
    tcp_fixtures_with(view, port, FakeInterfaceSource::loopback_only())
}

fn initiator_view() -> Arc<FakeTrustView> {
    let initiator_view = FakeTrustView::arc();
    initiator_view.set_static_key_pair(key_pair(1));
    initiator_view.set_standing(key_pair(2).fingerprint(), PeerStanding::TrustedByPairing);
    initiator_view
}

fn tcp_fixtures_with(
    view: &Arc<FakeTrustView>,
    port: u16,
    interface_source: Arc<FakeInterfaceSource>,
) -> (SessionConnector, SessionListener) {
    tcp_fixtures_between(&initiator_view(), view, port, interface_source)
}

fn tcp_fixtures_between(
    initiator_view: &Arc<FakeTrustView>,
    view: &Arc<FakeTrustView>,
    port: u16,
    interface_source: Arc<FakeInterfaceSource>,
) -> (SessionConnector, SessionListener) {
    let fixtures = Fixtures::with_view(Arc::clone(view));
    let context = fixtures.tcp_context();
    let initiator_view: Arc<dyn LocalTrustView> = initiator_view.clone();
    let connector = SessionConnector::builder()
        .local_device_hello(sample_device_hello())
        .context(
            crate::SessionContext::builder()
                .trust_view(initiator_view)
                .pairing_admission(fixtures.pairing_admission.clone())
                .handshake_timeouts(HandshakeTimeouts::for_a_loaded_machine())
                .event_stream(context.event_stream().clone())
                .build(),
        )
        .interface_source(FakeInterfaceSource::loopback_only())
        .allows_loopback(true)
        .build();
    let listener = SessionListener::builder()
        .announced_port(port)
        .local_device_hello(sample_device_hello())
        .context(context)
        .interface_source(interface_source)
        .binds_loopback(true)
        .build();
    (connector, listener)
}

async fn address_when_listening(watcher: &mut watch::Receiver<Vec<SocketAddrV4>>) -> SocketAddrV4 {
    let listening = timeout(TCP_WAIT, watcher.wait_for(|addresses| !addresses.is_empty()))
        .await
        .unwrap()
        .unwrap();
    listening[0]
}

async fn wait_until_closed(watcher: &mut watch::Receiver<Vec<SocketAddrV4>>) {
    timeout(TCP_WAIT, watcher.wait_for(Vec::is_empty))
        .await
        .unwrap()
        .unwrap();
}

async fn started(listener: SessionListener) -> (RunningSessionListener, SocketAddrV4) {
    let running = listener.start();
    let address = address_when_listening(&mut running.listening_addresses()).await;
    (running, address)
}

#[tokio::test]
async fn two_devices_connect_over_loopback_tcp_and_exchange_a_message() {
    let view = trusted_view();
    let (connector, listener) = tcp_fixtures(&view, 0);
    let (running, address) = started(listener).await;
    let mut accepted = running.subscribe();

    let initiator = connector
        .connect(
            address,
            ExpectedPeer::Fingerprint(key_pair(2).fingerprint()),
            presence_intent(),
        )
        .await
        .unwrap();
    let mut responder = timeout(TCP_WAIT, accepted.next()).await.unwrap().unwrap();
    let mut inbound = responder.subscribe().unwrap();
    initiator.send_record(control_record(PRESENCE_STATUS)).await.unwrap();

    assert!(matches!(
        next_inbound_over_tcp(&mut inbound).await,
        SessionInbound::Message(ControlMessage::PresenceStatus(_))
    ));
    initiator.close_gracefully();
    assert_eq!(
        next_inbound_over_tcp(&mut inbound).await,
        SessionInbound::Ended(SessionEndReason::PeerClosed)
    );
}

async fn next_message(stream: &mut SessionInboundStream) -> ControlMessage {
    match next_inbound_over_tcp(stream).await {
        SessionInbound::Message(message) => message,
        other => panic!("no message but {other:?}"),
    }
}

async fn exchange_code(initiator: &mut SessionConnection, responder: &mut SessionConnection) -> (SasCode, SasCode) {
    let mut to_initiator = initiator.subscribe().unwrap();
    let mut to_responder = responder.subscribe().unwrap();
    let pairing_request = ControlMessage::PairingRequest(PairingRequest { pairing_token: None });
    initiator.send_message(&pairing_request).await.unwrap();
    assert_eq!(next_message(&mut to_responder).await, pairing_request);

    let Ok(SasExchangeStart::Responder { exchange, commitment }) = responder.start_sas_exchange() else {
        panic!("the responder did not commit");
    };
    let commitment = SasValue::from_bytes(*commitment.as_bytes());
    let message = ControlMessage::SasCommitment(SasCommitment { commitment });
    responder.send_message(&message).await.unwrap();

    let Ok(SasExchangeStart::Initiator(initiator_exchange)) = initiator.start_sas_exchange() else {
        panic!("the initiator committed");
    };
    let ControlMessage::SasCommitment(received) = next_message(&mut to_initiator).await else {
        panic!("no commitment");
    };
    let commitment = SasCommitmentValue::from_bytes(*received.commitment.as_bytes());
    let awaiting_reveal = initiator_exchange.accept_commitment(commitment).unwrap();
    let initiator_nonce = SasValue::from_bytes(*awaiting_reveal.initiator_nonce().as_bytes());
    let message = ControlMessage::SasNonce(SasNonce { initiator_nonce });
    initiator.send_message(&message).await.unwrap();

    let ControlMessage::SasNonce(received) = next_message(&mut to_responder).await else {
        panic!("no nonce");
    };
    let opening = exchange
        .reveal(&SasNonceValue::from_bytes(*received.initiator_nonce.as_bytes()))
        .unwrap();
    let responder_nonce = SasValue::from_bytes(*opening.responder_nonce.as_bytes());
    let message = ControlMessage::SasReveal(SasReveal { responder_nonce });
    responder.send_message(&message).await.unwrap();

    let ControlMessage::SasReveal(received) = next_message(&mut to_initiator).await else {
        panic!("no reveal");
    };
    let code = awaiting_reveal
        .check_reveal(&SasNonceValue::from_bytes(*received.responder_nonce.as_bytes()))
        .unwrap();
    (code, opening.code)
}

#[tokio::test]
async fn each_session_over_loopback_tcp_gives_both_devices_one_code_of_its_own() {
    let view = trusted_view();
    let (connector, listener) = tcp_fixtures(&view, 0);
    let (running, address) = started(listener).await;
    let mut accepted = running.subscribe();
    let mut codes = HashSet::new();

    for _ in 0..3 {
        let mut initiator = connector
            .connect(
                address,
                ExpectedPeer::Fingerprint(key_pair(2).fingerprint()),
                ConnectionIntent::control(),
            )
            .await
            .unwrap();
        let mut responder = timeout(TCP_WAIT, accepted.next()).await.unwrap().unwrap();

        let (initiator_code, responder_code) = exchange_code(&mut initiator, &mut responder).await;

        assert!(initiator_code == responder_code);
        codes.insert(initiator_code.number());
        initiator.close_gracefully();
    }

    assert!(codes.len() > 1, "three sessions gave one code");
}

#[tokio::test]
async fn an_unknown_device_over_tcp_is_refused_with_untrusted_peer_for_control_and_for_presence() {
    let view = FakeTrustView::arc();
    let (connector, listener) = tcp_fixtures(&view, 0);
    let (_running, address) = started(listener).await;

    let control = connector
        .connect(address, ExpectedPeer::Unverified, ConnectionIntent::control())
        .await;
    assert!(matches!(
        control,
        Err(SessionError::RefusedByPeer(ErrorCode::UntrustedPeer))
    ));

    let presence = connector
        .connect(
            address,
            ExpectedPeer::Fingerprint(key_pair(2).fingerprint()),
            presence_intent(),
        )
        .await;
    assert!(matches!(
        presence,
        Err(SessionError::RefusedByPeer(ErrorCode::UntrustedPeer))
    ));
}

async fn assert_a_trust_change_during_the_connect_refuses_the_session(change: impl FnOnce(&FakeTrustView)) {
    let outgoing_view = initiator_view();
    let (connector, listener) =
        tcp_fixtures_between(&outgoing_view, &trusted_view(), 0, FakeInterfaceSource::loopback_only());
    let (_running, address) = started(listener).await;
    let expected_peer = ExpectedPeer::Fingerprint(key_pair(2).fingerprint());
    let mut connecting = std::pin::pin!(connector.connect(address, expected_peer, presence_intent()));
    assert!(futures::poll!(&mut connecting).is_pending());

    change(&outgoing_view);
    let outcome = timeout(TCP_WAIT, connecting).await.unwrap();

    assert!(
        matches!(outcome, Err(SessionError::RefusedLocally(ErrorCode::UntrustedPeer))),
        "the outcome was {:?}",
        outcome.as_ref().err()
    );
}

#[tokio::test]
async fn a_peer_removed_during_the_tcp_connect_gets_no_session() {
    assert_a_trust_change_during_the_connect_refuses_the_session(|view| {
        view.remove_device(key_pair(2).fingerprint());
    })
    .await;
}

#[tokio::test]
async fn an_identity_reset_during_the_tcp_connect_gets_no_session() {
    assert_a_trust_change_during_the_connect_refuses_the_session(FakeTrustView::reset_identity).await;
}

#[tokio::test]
async fn a_key_mismatch_ends_the_connection_before_message_three_is_sent() {
    let view = trusted_view();
    let (connector, listener) = tcp_fixtures(&view, 0);
    let (_running, address) = started(listener).await;

    let outcome = connector
        .connect(
            address,
            ExpectedPeer::Fingerprint(key_pair(9).fingerprint()),
            presence_intent(),
        )
        .await;

    assert!(matches!(
        outcome,
        Err(SessionError::Handshake(crate::HandshakeFailureKind::RemoteKeyMismatch))
    ));
}

#[tokio::test]
async fn a_hidden_device_has_no_listening_socket_until_the_pairing_screen_opens_and_open_sessions_stay() {
    let view = trusted_view();
    let port = free_loopback_port();
    let (connector, listener) = tcp_fixtures(&view, port);
    let running = listener.start();
    let mut watcher = running.listening_addresses();
    let mut accepted = running.subscribe();
    let address = address_when_listening(&mut watcher).await;
    let initiator = connector
        .connect(
            address,
            ExpectedPeer::Fingerprint(key_pair(2).fingerprint()),
            presence_intent(),
        )
        .await
        .unwrap();
    let mut responder = timeout(TCP_WAIT, accepted.next()).await.unwrap().unwrap();
    let mut inbound = responder.subscribe().unwrap();

    view.set_visibility(PresenceVisibility::Hidden);
    wait_until_closed(&mut watcher).await;

    let refused = TcpStream::connect(address).await.unwrap_err();
    assert_eq!(refused.kind(), ErrorKind::ConnectionRefused);
    initiator.send_record(control_record(PRESENCE_STATUS)).await.unwrap();
    assert!(matches!(
        next_inbound_over_tcp(&mut inbound).await,
        SessionInbound::Message(ControlMessage::PresenceStatus(_))
    ));

    view.set_pairing_screen_open(true);
    assert_eq!(address_when_listening(&mut watcher).await, address);
    assert!(TcpStream::connect(address).await.is_ok());

    view.set_pairing_screen_open(false);
    wait_until_closed(&mut watcher).await;
    assert!(TcpStream::connect(address).await.is_err());
}

#[tokio::test]
async fn a_responder_that_refuses_the_version_or_is_busy_closes_gracefully_without_a_reset() {
    let view = trusted_view();
    let (_connector, listener) = tcp_fixtures(&view, 0);
    let (_running, address) = started(listener).await;
    let mut stream = TcpStream::connect(address).await.unwrap();
    tokio::io::AsyncWriteExt::write_all(&mut stream, b"WDT2\0\0\0\0")
        .await
        .unwrap();

    let mut answer = Vec::new();
    timeout(TCP_WAIT, stream.read_to_end(&mut answer))
        .await
        .unwrap()
        .unwrap();

    assert_eq!(answer, b"WDT2\0\x01\0\0");
}

#[tokio::test]
async fn an_aborted_session_writer_resets_the_tcp_connection() {
    let listener = tokio::net::TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).await.unwrap();
    let connecting = TcpStream::connect(listener.local_addr().unwrap());
    let (client, (mut server, _)) = tokio::join!(async { connecting.await.unwrap() }, async {
        listener.accept().await.unwrap()
    });
    let (read_half, write_half) = client.into_split();
    let (_command_sender, command_receiver) = mpsc::channel(1);
    let (_activity_sender, activity_receiver) = watch::channel(SessionActivity::Idle);
    let (end_sender, _end_receiver) = watch::channel(None);
    let (initiator_ciphers, _) = finished_sessions();
    let standing = SessionStanding::builder()
        .trust_view(trusted_view())
        .remote_fingerprint(key_pair(2).fingerprint())
        .admitted_standing(PeerStanding::TrustedByPairing)
        .identity_generation(0)
        .revocation_count(0)
        .build();
    let close = CloseSignal::builder().standing(standing.clone()).build();
    let writer = SessionWriter::builder()
        .sink(TcpSink::builder().half(Some(write_half)).build())
        .cipher(initiator_ciphers.0)
        .commands(command_receiver)
        .close(close.clone())
        .binding(SessionBinding::new(None, None))
        .activity(activity_receiver)
        .end(end_sender)
        .standing(standing)
        .build();
    let running = tokio::spawn(writer.run());

    close.request(CloseMode::Abort);
    timeout(TCP_WAIT, running).await.unwrap().unwrap();
    drop(read_half);

    let mut received = Vec::new();
    let error = timeout(TCP_WAIT, server.read_to_end(&mut received))
        .await
        .unwrap()
        .unwrap_err();
    assert_eq!(error.kind(), ErrorKind::ConnectionReset);
}

fn error_code_of(record: &Record) -> Option<ErrorCode> {
    let Record::ControlMessage { body } = record else {
        return None;
    };
    match ControlMessage::decode(body) {
        Ok(ControlMessage::Error(error)) => Some(error.code),
        _ => None,
    }
}

#[tokio::test(start_paused = true)]
async fn a_trust_removal_skips_the_queued_records_and_untrusted_peer_is_the_last_record() {
    let view = trusted_view();
    let (connection, _inbound, mut script) = responder_against_script_over(
        DuplexEnd::pair_with_capacity(DUPLEX_CAPACITY_BYTES),
        Arc::clone(&view),
        &presence_intent(),
    )
    .await;
    for _ in 0..70 {
        connection.send_record(Record::Pong).await.unwrap();
    }

    view.remove_device(key_pair(1).fingerprint());
    tokio::task::yield_now().await;

    let mut pongs = 0;
    let mut last = None;
    while let Some(record) = script.read_record_until_closed().await {
        if record == Record::Pong {
            pongs += 1;
        }
        last = Some(record);
    }
    assert_eq!(pongs, DUPLEX_CAPACITY_BYTES.div_ceil(PONG_FRAME_BYTES));
    assert_eq!(error_code_of(&last.unwrap()), Some(ErrorCode::UntrustedPeer));
}

#[tokio::test(start_paused = true)]
async fn a_lagged_revocation_stream_rechecks_the_standing_and_closes_only_when_trust_is_gone() {
    let view = trusted_view();
    let (_connection, mut inbound, mut script) = responder_against_script(Arc::clone(&view), &presence_intent()).await;
    let other = key_pair(7).fingerprint();
    for _ in 0..20 {
        view.remove_device(other);
    }
    send_from_script(&mut script, &control_record(PRESENCE_STATUS)).await;
    assert!(matches!(
        next_inbound(&mut inbound).await,
        SessionInbound::Message(ControlMessage::PresenceStatus(_))
    ));

    view.set_standing(key_pair(1).fingerprint(), PeerStanding::Unknown);
    for _ in 0..20 {
        view.remove_device(other);
    }
    assert_eq!(
        next_inbound(&mut inbound).await,
        SessionInbound::Ended(SessionEndReason::RefusedLocally(ErrorCode::UntrustedPeer))
    );
}

#[tokio::test]
async fn refused_connections_keep_counting_as_pending_until_their_socket_is_closed() {
    let view = trusted_view();
    let (_connector, listener) = tcp_fixtures(&view, 0);
    let (_running, address) = started(listener).await;
    let mut held = Vec::new();
    let mut answers = 0;
    for _ in 0..17 {
        let mut stream = TcpStream::connect(address).await.unwrap();
        let _ = tokio::io::AsyncWriteExt::write_all(&mut stream, b"WDT2\0\0\0\0").await;
        let mut answer = [0_u8; 8];
        let read = timeout(TCP_WAIT, stream.read_exact(&mut answer)).await;
        if matches!(read, Ok(Ok(_))) {
            answers += 1;
        }
        held.push(stream);
    }

    assert_eq!(answers, 4);
}

#[tokio::test(start_paused = true)]
async fn a_peer_that_never_reads_its_answers_fails_the_session_with_a_write_stall() {
    let (_connection, mut inbound, mut script) =
        responder_against_script_over(DuplexEnd::pair_with_capacity(512), trusted_view(), &presence_intent()).await;
    for _ in 0..200 {
        let frame = script.seal_frame(&control_record(r#"{"type":"pairingRequest"}"#));
        let _ = tokio::io::AsyncWriteExt::write_all(&mut script.end.writer, &frame).await;
    }

    assert_eq!(
        next_inbound(&mut inbound).await,
        SessionInbound::Ended(SessionEndReason::Failed(TransportFailure::WriteStall))
    );
}

#[tokio::test(start_paused = true)]
async fn a_revocation_is_seen_while_the_application_is_not_taking_messages() {
    let view = trusted_view();
    let (_connection, mut inbound, mut script) = responder_against_script(Arc::clone(&view), &presence_intent()).await;
    for _ in 0..70 {
        send_from_script(&mut script, &control_record(PRESENCE_STATUS)).await;
    }
    tokio::task::yield_now().await;

    view.remove_device(key_pair(1).fingerprint());

    let mut last = None;
    while let Some(item) = timeout(Duration::from_secs(300), inbound.next()).await.unwrap() {
        last = Some(item);
    }
    assert_eq!(
        last,
        Some(SessionInbound::Ended(SessionEndReason::RefusedLocally(
            ErrorCode::UntrustedPeer
        )))
    );
}

#[tokio::test]
async fn the_listener_binds_again_on_its_port_when_the_interfaces_change() {
    let view = trusted_view();
    let interfaces = FakeInterfaceSource::loopback_only();
    let (_connector, listener) = tcp_fixtures_with(&view, 0, Arc::clone(&interfaces));
    let running = listener.start();
    let mut watcher = running.listening_addresses();
    let address = address_when_listening(&mut watcher).await;

    interfaces.replace(vec![FakeInterfaceSource::loopback(false)]);
    wait_until_closed(&mut watcher).await;
    assert!(TcpStream::connect(address).await.is_err());

    interfaces.replace(vec![FakeInterfaceSource::loopback(true)]);
    assert_eq!(address_when_listening(&mut watcher).await, address);
    assert!(TcpStream::connect(address).await.is_ok());
}

#[tokio::test]
async fn a_listener_without_the_test_option_never_binds_loopback() {
    let view = trusted_view();
    let context = Fixtures::with_view(Arc::clone(&view)).tcp_context();
    let listener = SessionListener::builder()
        .announced_port(0)
        .local_device_hello(sample_device_hello())
        .context(context)
        .interface_source(FakeInterfaceSource::loopback_only())
        .build();

    let running = listener.start();
    let mut watcher = running.listening_addresses();
    let bound = timeout(
        Duration::from_millis(500),
        watcher.wait_for(|addresses| !addresses.is_empty()),
    )
    .await
    .is_ok();

    assert!(!bound, "{:?}", watcher.borrow());
}

#[tokio::test]
async fn an_open_session_and_the_bound_socket_survive_an_address_that_keeps_failing_to_bind_and_hiding() {
    let view = trusted_view();
    let interfaces = FakeInterfaceSource::loopback_only();
    let (connector, listener) = tcp_fixtures_with(&view, 0, Arc::clone(&interfaces));
    let running = listener.start();
    let mut watcher = running.listening_addresses();
    let mut accepted = running.subscribe();
    let address = address_when_listening(&mut watcher).await;
    let initiator = connector
        .connect(
            address,
            ExpectedPeer::Fingerprint(key_pair(2).fingerprint()),
            presence_intent(),
        )
        .await
        .unwrap();
    let mut responder = timeout(TCP_WAIT, accepted.next()).await.unwrap().unwrap();
    let mut inbound = responder.subscribe().unwrap();
    let unassigned = crate::NetworkInterface::builder()
        .name("unassigned".to_owned())
        .address(Ipv4Addr::new(10, 254, 253, 252))
        .prefix_length(24)
        .is_up(true)
        .build();

    interfaces.replace(vec![FakeInterfaceSource::loopback(true), unassigned]);
    watcher.mark_unchanged();
    tokio::time::sleep(Duration::from_millis(2_500)).await;

    assert!(!watcher.has_changed().unwrap());
    assert_eq!(*watcher.borrow(), vec![address]);
    initiator.send_record(control_record(PRESENCE_STATUS)).await.unwrap();
    assert!(matches!(
        next_inbound_over_tcp(&mut inbound).await,
        SessionInbound::Message(ControlMessage::PresenceStatus(_))
    ));

    view.set_visibility(PresenceVisibility::Hidden);
    wait_until_closed(&mut watcher).await;
    initiator.send_record(control_record(PRESENCE_STATUS)).await.unwrap();
    assert!(matches!(
        next_inbound_over_tcp(&mut inbound).await,
        SessionInbound::Message(ControlMessage::PresenceStatus(_))
    ));
}

#[tokio::test]
async fn a_failed_handshake_publishes_a_session_closed_trace_and_ends_the_phase() {
    let view = trusted_view();
    let (connector, listener) = tcp_fixtures(&view, 0);
    let event_stream = connector.event_stream();
    let mut traces = Box::pin(event_stream.subscribe::<SessionClosedTrace>());
    let mut phases = Box::pin(event_stream.subscribe::<SessionPhaseChanged>());
    let (_running, address) = started(listener).await;

    let mut stream = TcpStream::connect(address).await.unwrap();
    tokio::io::AsyncWriteExt::write_all(&mut stream, b"XXXX\x01\0\0\0")
        .await
        .unwrap();

    let trace = timeout(TCP_WAIT, traces.next()).await.unwrap().unwrap().unwrap();
    assert_eq!(trace.reason.wire_name(), "protocolViolation");
    assert_eq!(trace.failure_kind, Some(HandshakeFailureKind::PreambleInvalid));
    let mut observed = Vec::new();
    while observed.last() != Some(&SessionPhase::Closed) {
        let changed = timeout(TCP_WAIT, phases.next()).await.unwrap().unwrap().unwrap();
        observed.push(changed.phase);
    }
    assert_eq!(observed, [SessionPhase::Handshaking, SessionPhase::Closed]);
}

#[tokio::test]
async fn a_refused_connect_attempt_publishes_a_session_closed_trace() {
    let view = trusted_view();
    let (connector, _listener) = tcp_fixtures(&view, 0);
    let mut traces = Box::pin(connector.event_stream().subscribe::<SessionClosedTrace>());
    let closed_address = SocketAddrV4::new(Ipv4Addr::LOCALHOST, free_loopback_port());

    let outcome = connector
        .connect(closed_address, ExpectedPeer::Unverified, ConnectionIntent::control())
        .await;

    assert!(outcome.is_err());
    let trace = timeout(TCP_WAIT, traces.next()).await.unwrap().unwrap().unwrap();
    assert_eq!(trace.reason.wire_name(), "connectionRefused");
}

#[tokio::test]
async fn after_an_identity_reset_both_the_listener_and_the_connector_handshake_with_the_new_key() {
    let view = trusted_view();
    view.set_visibility(PresenceVisibility::Everyone);
    let initiator_view = initiator_view();
    let (connector, listener) = tcp_fixtures_between(&initiator_view, &view, 0, FakeInterfaceSource::loopback_only());
    let (running, address) = started(listener).await;
    let mut accepted = running.subscribe();

    view.reset_identity();
    initiator_view.reset_identity();
    let initiator = connector
        .connect(address, ExpectedPeer::Unverified, ConnectionIntent::control())
        .await
        .unwrap();
    let responder = timeout(TCP_WAIT, accepted.next()).await.unwrap().unwrap();

    assert_eq!(
        initiator.remote_fingerprint,
        crate::LocalTrustView::static_key_pair(&*view).fingerprint()
    );
    assert_ne!(initiator.remote_fingerprint, key_pair(2).fingerprint());
    assert_eq!(
        responder.remote_fingerprint,
        crate::LocalTrustView::static_key_pair(&*initiator_view).fingerprint()
    );
    assert_ne!(responder.remote_fingerprint, key_pair(1).fingerprint());
}

#[tokio::test]
async fn a_connector_without_the_test_option_refuses_a_loopback_destination() {
    let connector = SessionConnector::builder()
        .local_device_hello(sample_device_hello())
        .context(Fixtures::with_view(initiator_view()).tcp_context())
        .interface_source(FakeInterfaceSource::loopback_only())
        .build();

    let outcome = connector
        .connect(
            SocketAddrV4::new(Ipv4Addr::LOCALHOST, 9),
            ExpectedPeer::Fingerprint(key_pair(2).fingerprint()),
            presence_intent(),
        )
        .await;

    assert!(matches!(outcome, Err(SessionError::AddressNotLocal)));
}

#[cfg(target_os = "linux")]
mod eviction_over_tcp {
    use tokio::io::Interest;
    use tokio::net::tcp::{OwnedReadHalf, OwnedWriteHalf};

    use super::*;
    use crate::{FrameReader, InitiatorHandshake, TrustObservation};

    async fn stranger_over_tcp(address: SocketAddrV4, seed: u8) -> (FrameReader<OwnedReadHalf>, OwnedWriteHalf) {
        let view = FakeTrustView::arc();
        view.set_static_key_pair(key_pair(seed));
        let trust_view: Arc<dyn LocalTrustView> = view;
        let expected_peer = ExpectedPeer::Fingerprint(key_pair(2).fingerprint());
        let (read_half, mut write_half) = TcpStream::connect(address).await.unwrap().into_split();
        let mut frames = FrameReader::new(read_half);
        InitiatorHandshake::builder()
            .expected_peer(expected_peer)
            .connection_intent(ConnectionIntent::control())
            .local_device_hello(sample_device_hello())
            .trust_observation(TrustObservation::starting_now(&*trust_view, expected_peer))
            .handshake_timeouts(crate::HandshakeTimeouts::for_a_loaded_machine())
            .trust_view(trust_view)
            .build()
            .run(&mut frames, &mut write_half)
            .await
            .unwrap();
        (frames, write_half)
    }

    #[tokio::test]
    async fn the_ninth_closing_stranger_resets_the_first_one_over_tcp() {
        let view = FakeTrustView::arc();
        view.set_visibility(PresenceVisibility::Everyone);
        let fixtures = Fixtures::with_view(view);
        let listener = SessionListener::builder()
            .announced_port(0)
            .local_device_hello(sample_device_hello())
            .context(fixtures.tcp_context())
            .interface_source(FakeInterfaceSource::loopback_only())
            .binds_loopback(true)
            .build();
        let (running, address) = started(listener).await;
        let mut accepted = running.subscribe();
        let (mut first, _first_sink) = stranger_over_tcp(address, 10).await;
        let first_session = accepted.next().await.unwrap();
        let (mut ninth, _ninth_sink) = stranger_over_tcp(address, 11).await;
        let ninth_session = accepted.next().await.unwrap();

        first_session.close_gracefully();
        let mut rest = Vec::new();
        let end_of_the_first = first.source_mut().read_to_end(&mut rest);
        timeout(TCP_WAIT, end_of_the_first).await.unwrap().unwrap();
        let _seven_others: Vec<_> = (0..7)
            .map(|_| fixtures.connection_limits.take_closing_place(watch::channel(false).0))
            .collect();
        ninth_session.close_gracefully();

        let first_stream = AsRef::<TcpStream>::as_ref(first.source_mut());
        timeout(Duration::from_secs(3), first_stream.ready(Interest::ERROR))
            .await
            .expect("no reset arrived")
            .unwrap();
        assert_eq!(
            first_stream.take_error().unwrap().unwrap().kind(),
            ErrorKind::BrokenPipe
        );
        let ninth_stream = AsRef::<TcpStream>::as_ref(ninth.source_mut());
        assert!(ninth_stream.take_error().unwrap().is_none());
    }
}
