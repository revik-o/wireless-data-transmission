use std::io::ErrorKind;
use std::net::{Ipv4Addr, SocketAddrV4};
use std::sync::Arc;
use std::time::Duration;

use futures::StreamExt;
use tokio::io::AsyncReadExt;
use tokio::net::TcpStream;
use tokio::sync::{mpsc, watch};
use tokio::time::{advance, timeout};
use tokio_stream::wrappers::ReceiverStream;
use wdt_protocol::{ControlMessage, DataSegment, ErrorCode, PresenceVisibility, Record};

use crate::conformance_tests::scripted_peer::{DuplexEnd, Fixtures, InitiatorScript, ScriptedPeer};
use crate::session_writer::PriorityClose;
use crate::test_support::{FakeTrustView, finished_sessions, key_pair, sample_device_hello};
use crate::{
    ConnectionIntent, ConnectionLimits, ConnectionPurpose, ExpectedPeer, LocalTrustView, PeerStanding,
    RunningSessionListener, SessionActivity, SessionConnection, SessionConnector, SessionEndReason, SessionError,
    SessionInbound, SessionListener, SessionWriter, TransportFailure,
};

const PRESENCE_STATUS: &str = r#"{"type":"presenceStatus","visibility":"everyone"}"#;
const TRANSFER: &str = "6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b";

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

async fn next_inbound(stream: &mut ReceiverStream<SessionInbound>) -> SessionInbound {
    timeout(Duration::from_secs(300), stream.next()).await.unwrap().unwrap()
}

async fn responder_against_script(
    view: Arc<FakeTrustView>,
    intent: &ConnectionIntent,
) -> (SessionConnection, ReceiverStream<SessionInbound>, ScriptedPeer) {
    responder_against_script_over(DuplexEnd::pair(), view, intent).await
}

async fn responder_against_script_over(
    ends: (DuplexEnd, DuplexEnd),
    view: Arc<FakeTrustView>,
    intent: &ConnectionIntent,
) -> (SessionConnection, ReceiverStream<SessionInbound>, ScriptedPeer) {
    let fixtures = Fixtures {
        trust_view: Arc::clone(&view),
        connection_limits: Arc::new(ConnectionLimits::default()),
    };
    let payload = intent.encode().unwrap();
    let script = InitiatorScript::builder().intent_payload(&payload).build();
    let run = fixtures
        .run_responder_against_script_over(ends, &key_pair(1), &script)
        .await;
    let trust_view: Arc<dyn LocalTrustView> = view;
    let mut connection = SessionConnection::start(
        run.outcome.unwrap(),
        run.device.reader,
        run.device.writer,
        &trust_view,
        &fixtures.connection_limits,
    );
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
    let limits: Arc<ConnectionLimits> = Arc::default();
    let initiator_fixtures = Fixtures {
        trust_view: Arc::clone(&initiator_view),
        connection_limits: Arc::clone(&limits),
    };
    let responder_fixtures = Fixtures {
        trust_view: Arc::clone(&responder_view),
        connection_limits: Arc::clone(&limits),
    };
    let (mut initiator_end, mut responder_end) = DuplexEnd::pair();
    let expected = ExpectedPeer::Fingerprint(key_pair(2).fingerprint());
    let (initiated, responded) = tokio::join!(
        initiator_fixtures.run_initiator(&mut initiator_end, expected, intent),
        responder_fixtures.run_responder(&mut responder_end),
    );
    let initiator_view: Arc<dyn LocalTrustView> = initiator_view;
    let responder_view: Arc<dyn LocalTrustView> = responder_view;
    (
        SessionConnection::start(
            initiated.unwrap(),
            initiator_end.reader,
            initiator_end.writer,
            &initiator_view,
            &limits,
        ),
        SessionConnection::start(
            responded.unwrap(),
            responder_end.reader,
            responder_end.writer,
            &responder_view,
            &limits,
        ),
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
    assert!(initiator.sas_code == responder.sas_code);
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
    let limits: Arc<ConnectionLimits> = Arc::default();
    let trust_view: Arc<dyn LocalTrustView> = view.clone();
    let allow_everything: crate::AddressCheck = Arc::new(|_| true);
    let connector = SessionConnector::builder()
        .static_key_pair(Arc::new(key_pair(1)))
        .local_device_hello(sample_device_hello())
        .trust_view(Arc::clone(&trust_view))
        .connection_limits(Arc::clone(&limits))
        .destination_address_check(Arc::clone(&allow_everything))
        .build();
    let listener = SessionListener::builder()
        .bind_address(SocketAddrV4::new(Ipv4Addr::LOCALHOST, port))
        .static_key_pair(Arc::new(key_pair(2)))
        .local_device_hello(sample_device_hello())
        .trust_view(trust_view)
        .connection_limits(limits)
        .source_address_check(allow_everything)
        .build();
    (connector, listener)
}

async fn address_when_listening(watcher: &mut watch::Receiver<Option<SocketAddrV4>>) -> SocketAddrV4 {
    let listening = timeout(Duration::from_secs(5), watcher.wait_for(Option::is_some))
        .await
        .unwrap()
        .unwrap();
    (*listening).unwrap()
}

async fn wait_until_closed(watcher: &mut watch::Receiver<Option<SocketAddrV4>>) {
    timeout(Duration::from_secs(5), watcher.wait_for(Option::is_none))
        .await
        .unwrap()
        .unwrap();
}

async fn started(listener: SessionListener) -> (RunningSessionListener, SocketAddrV4) {
    let running = listener.start();
    let address = address_when_listening(&mut running.listening_address()).await;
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
    let mut responder = timeout(Duration::from_secs(5), accepted.next()).await.unwrap().unwrap();
    let mut inbound = responder.subscribe().unwrap();
    initiator.send_record(control_record(PRESENCE_STATUS)).await.unwrap();

    assert!(matches!(
        next_inbound(&mut inbound).await,
        SessionInbound::Message(ControlMessage::PresenceStatus(_))
    ));
    initiator.close();
    assert_eq!(
        next_inbound(&mut inbound).await,
        SessionInbound::Ended(SessionEndReason::PeerClosed)
    );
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
    let mut watcher = running.listening_address();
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
    let mut responder = timeout(Duration::from_secs(5), accepted.next()).await.unwrap().unwrap();
    let mut inbound = responder.subscribe().unwrap();

    view.set_visibility(PresenceVisibility::Hidden);
    wait_until_closed(&mut watcher).await;

    let refused = TcpStream::connect(address).await.unwrap_err();
    assert_eq!(refused.kind(), ErrorKind::ConnectionRefused);
    initiator.send_record(control_record(PRESENCE_STATUS)).await.unwrap();
    assert!(matches!(
        next_inbound(&mut inbound).await,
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
    timeout(Duration::from_secs(5), stream.read_to_end(&mut answer))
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
    let (priority_sender, priority_receiver) = mpsc::channel(1);
    let (_activity_sender, activity_receiver) = watch::channel(SessionActivity::Idle);
    let (failure_sender, _failure_receiver) = watch::channel(None);
    let (initiator_ciphers, _) = finished_sessions();
    let writer = SessionWriter::builder()
        .sink(write_half)
        .cipher(initiator_ciphers.0)
        .commands(command_receiver)
        .priority_close(priority_receiver)
        .activity(activity_receiver)
        .failure(failure_sender)
        .build();
    let running = tokio::spawn(writer.run());

    priority_sender.send(PriorityClose::Abort).await.unwrap();
    running.await.unwrap();
    drop(read_half);

    let mut received = Vec::new();
    let error = server.read_to_end(&mut received).await.unwrap_err();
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
        DuplexEnd::pair_with_capacity(512),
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
    assert!(pongs < 40, "{pongs} queued records still reached the removed device");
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
        let read = timeout(Duration::from_millis(500), stream.read_exact(&mut answer)).await;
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

#[tokio::test(start_paused = true)]
async fn closing_a_session_skips_its_queued_records() {
    let (connection, _inbound, mut script) =
        responder_against_script_over(DuplexEnd::pair_with_capacity(512), trusted_view(), &presence_intent()).await;
    for _ in 0..70 {
        connection.send_record(Record::Pong).await.unwrap();
    }

    connection.close();
    tokio::task::yield_now().await;

    let mut pongs = 0;
    while script.read_record_until_closed().await.is_some() {
        pongs += 1;
    }
    assert!(pongs < 40, "{pongs} queued records were written after close");
}
