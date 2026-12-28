use std::time::Duration;

use futures::StreamExt;
use tokio::io::AsyncWriteExt;
use tokio::runtime::Handle;
use tokio::time::{Instant, sleep, sleep_until, timeout};
use wdt_crypto::{DeviceFingerprint, NoiseRole};
use wdt_protocol::{ControlMessage, DataSegment, ErrorCode, PairingToken, Record};

use crate::conformance_tests::scripted_peer::{DuplexEnd, EVENT_LIMIT, Fixtures, InitiatorScript, ScriptedPeer};
use crate::test_support::key_pair;
use crate::{
    AbortableSink, AbortableSource, ConnectionIntent, ConnectionPurpose, ExpectedPeer, FrameReader, PeerStanding,
    SessionConnection, SessionEndReason, SessionError, SessionInbound, SessionInboundStream,
};

pub const QUEUE_CAPACITY: usize = 64;
pub const STRANGER_QUEUE_CAPACITY: usize = 16;
pub const MORE_THAN_THE_QUEUE: usize = QUEUE_CAPACITY + 6;
pub const SMALL_SOCKET_BYTES: usize = 512;
pub const LARGER_THAN_THE_SMALL_SOCKET: usize = 600;
pub const TASKS_PER_SESSION: usize = 3;
pub const TRANSFER: &str = "6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b";
pub const TOKEN: &str = "JBSWY3DPEHPK3PXPJBSWY3DPEE";
pub const OFFER: &str = r#"{"type":"transferOffer","transferIdentifier":"6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b","title":"t","itemCount":1,"items":[{"itemIndex":0,"displayName":"a","itemKind":"file","sizeBytes":1}],"manifestStreaming":false,"clipboardContentKind":"none","sentAtEpochMilliseconds":1}"#;

pub struct Session {
    pub connection: SessionConnection,
    pub inbound: SessionInboundStream,
    pub script: ScriptedPeer,
}

pub fn peer() -> DeviceFingerprint {
    key_pair(1).fingerprint()
}

pub fn trusting_fixtures() -> Fixtures {
    let fixtures = Fixtures::everyone_visible();
    fixtures.trust_view.set_standing(peer(), PeerStanding::TrustedByPairing);
    fixtures
}

pub fn presence_intent() -> ConnectionIntent {
    ConnectionIntent::builder()
        .connection_purpose(ConnectionPurpose::Presence)
        .build()
}

fn started(
    fixtures: &Fixtures,
    established: crate::EstablishedHandshake,
    device: DuplexEnd,
    script: ScriptedPeer,
) -> Session {
    let mut connection = fixtures.start_connection(established, device);
    let inbound = connection.subscribe().unwrap();
    Session {
        connection,
        inbound,
        script,
    }
}

pub async fn open_over(fixtures: &Fixtures, ends: (DuplexEnd, DuplexEnd), intent: &ConnectionIntent) -> Session {
    let payload = intent.encode().unwrap();
    let script = InitiatorScript::builder().intent_payload(&payload).build();
    let run = timeout(
        EVENT_LIMIT,
        fixtures.run_responder_against_script_over(ends, &key_pair(1), &script),
    )
    .await
    .expect("the handshake did not end");
    started(fixtures, run.outcome.unwrap(), run.device, run.script)
}

pub async fn open(fixtures: &Fixtures, intent: &ConnectionIntent) -> Session {
    open_over(fixtures, DuplexEnd::pair(), intent).await
}

pub async fn open_initiator(fixtures: &Fixtures, intent: ConnectionIntent) -> Session {
    let (device, peer_end) = DuplexEnd::pair();
    open_initiator_over(fixtures, device.reader, device.writer, peer_end, intent).await
}

pub async fn open_initiator_over<Source: AbortableSource, Sink: AbortableSink>(
    fixtures: &Fixtures,
    mut frames: FrameReader<Source>,
    mut sink: Sink,
    peer_end: DuplexEnd,
    intent: ConnectionIntent,
) -> Session {
    let mut script = ScriptedPeer::new(peer_end, &key_pair(2), NoiseRole::Responder);
    let expected_peer = ExpectedPeer::Fingerprint(key_pair(2).fingerprint());
    let handshake = fixtures.initiator(Some(key_pair(1)), None, expected_peer, intent);
    let (outcome, ()) = timeout(EVENT_LIMIT, async {
        tokio::join!(handshake.run(&mut frames, &mut sink), script.play_responder())
    })
    .await
    .expect("the handshake did not end");
    let _device_hello = script.read_record().await;
    let mut connection = fixtures.start_connection_over(outcome.unwrap(), frames, sink);
    let inbound = connection.subscribe().unwrap();
    Session {
        connection,
        inbound,
        script,
    }
}

pub async fn settle() {
    sleep(Duration::from_millis(1)).await;
}

pub fn control_record(text: &str) -> Record {
    Record::ControlMessage {
        body: text.as_bytes().to_vec(),
    }
}

pub fn numbered_record(number: usize) -> Record {
    control_record(&format!(
        r#"{{"type":"error","code":"internalError","detail":"{number}"}}"#
    ))
}

pub fn segment_of(payload_bytes: usize) -> Record {
    Record::DataSegment(
        DataSegment::builder()
            .entry_index(0)
            .chunk_index(0)
            .segment_offset(0)
            .payload(vec![0; payload_bytes])
            .build(),
    )
}

pub fn numbered_segment(number: usize) -> Record {
    Record::DataSegment(
        DataSegment::builder()
            .entry_index(u32::try_from(number).unwrap())
            .chunk_index(0)
            .segment_offset(0)
            .payload(vec![0; LARGER_THAN_THE_SMALL_SOCKET])
            .build(),
    )
}

pub fn numbered_segments(count: usize) -> Vec<Record> {
    (0..count).map(numbered_segment).collect()
}

pub async fn queue_segments(session: &Session, count: usize) {
    for number in 0..count {
        send_record(session, numbered_segment(number)).await.unwrap();
        if number == 0 {
            settle().await;
        }
    }
}

pub async fn open_small(fixtures: &Fixtures, intent: &ConnectionIntent) -> Session {
    open_over(fixtures, DuplexEnd::pair_with_capacity(SMALL_SOCKET_BYTES), intent).await
}

pub fn alive_tasks() -> usize {
    Handle::current().metrics().num_alive_tasks()
}

pub async fn assert_tasks_end_at(start: Instant, end: Duration) {
    sleep_until(start + end.checked_sub(Duration::from_millis(1)).unwrap()).await;
    assert!(alive_tasks() > 0, "no task left before {end:?}");
    sleep_until(start + end + Duration::from_millis(1)).await;
    assert_eq!(alive_tasks(), 0, "tasks left after {end:?}");
}

pub async fn assert_socket_dropped(session: &mut Session) {
    let written = timeout(EVENT_LIMIT, session.script.end.writer.write_all(b"late"))
        .await
        .expect("the write did not end");
    assert!(written.is_err(), "the session still holds its socket");
}

pub async fn send(session: &mut Session, record: &Record) {
    let frame = session.script.seal_frame(record);
    session.script.end.write_bytes(&frame).await;
}

pub async fn send_at_once(session: &mut Session, records: impl IntoIterator<Item = Record>) {
    let frames: Vec<u8> = records
        .into_iter()
        .flat_map(|record| session.script.seal_frame(&record))
        .collect();
    session.script.end.write_bytes(&frames).await;
}

pub async fn send_numbered(session: &mut Session, numbers: impl IntoIterator<Item = usize>) {
    for number in numbers {
        send(session, &numbered_record(number)).await;
    }
    settle().await;
}

pub async fn close_from_the_peer(session: &mut Session) {
    timeout(EVENT_LIMIT, session.script.end.writer.shutdown())
        .await
        .expect("the peer could not close")
        .unwrap();
}

pub async fn send_record(session: &Session, record: Record) -> Result<(), SessionError> {
    timeout(EVENT_LIMIT, session.connection.send_record(record))
        .await
        .expect("the record was neither taken nor refused")
}

pub async fn send_message(session: &Session, message: &ControlMessage) -> Result<(), SessionError> {
    timeout(EVENT_LIMIT, session.connection.send_message(message))
        .await
        .expect("the message was neither taken nor refused")
}

pub async fn fill_the_writer_queue(session: &Session) {
    let one_more = || timeout(Duration::from_millis(1), session.connection.send_record(Record::Pong));
    while matches!(one_more().await, Ok(Ok(()))) {}
}

pub fn number_of(item: &SessionInbound) -> Option<usize> {
    match item {
        SessionInbound::Message(ControlMessage::Error(error)) => {
            error.detail.as_ref().and_then(|detail| detail.as_text().parse().ok())
        }
        _ => None,
    }
}

pub fn numbers_of(records: &[SessionInbound]) -> Vec<usize> {
    records.iter().filter_map(number_of).collect()
}

pub async fn next_item(inbound: &mut SessionInboundStream) -> Option<SessionInbound> {
    timeout(EVENT_LIMIT, inbound.next())
        .await
        .expect("neither a record nor the end arrived")
}

pub async fn drain_to_end(inbound: &mut SessionInboundStream) -> (Vec<SessionInbound>, SessionEndReason) {
    let mut records = Vec::new();
    loop {
        match next_item(inbound).await.expect("the stream ended without a reason") {
            SessionInbound::Ended(reason) => {
                assert_eq!(next_item(inbound).await, None);
                return (records, reason);
            }
            record => records.push(record),
        }
    }
}

pub fn is_registered(fixtures: &Fixtures) -> bool {
    fixtures.session_registry.session_count(&peer()) == 1
}

pub async fn assert_open_until(fixtures: &Fixtures, start: Instant, end: Duration) {
    sleep_until(start + end.checked_sub(Duration::from_millis(1)).unwrap()).await;
    assert!(is_registered(fixtures), "ended before {end:?}");
    sleep_until(start + end + Duration::from_millis(1)).await;
    assert!(!is_registered(fixtures), "still open after {end:?}");
}

pub async fn next_sent_record(session: &mut Session) -> Record {
    timeout(EVENT_LIMIT, session.script.read_record())
        .await
        .expect("nothing was sent")
}

pub async fn records_until_closed(session: &mut Session) -> Vec<Record> {
    records_written_to(&mut session.script).await
}

pub async fn records_written_to(script: &mut ScriptedPeer) -> Vec<Record> {
    let mut records = Vec::new();
    while let Some(record) = timeout(Duration::from_secs(1), script.read_record_until_closed())
        .await
        .expect("the connection did not close")
    {
        records.push(record);
    }
    records
}

pub fn error_code_of(record: Option<&Record>) -> Option<ErrorCode> {
    let Some(Record::ControlMessage { body }) = record else {
        return None;
    };
    match ControlMessage::decode(body) {
        Ok(ControlMessage::Error(error)) => Some(error.code),
        _ => None,
    }
}

pub async fn open_token_session(fixtures: &Fixtures) -> Session {
    open_token_session_over(fixtures, DuplexEnd::pair()).await
}

pub async fn open_token_session_over(fixtures: &Fixtures, ends: (DuplexEnd, DuplexEnd)) -> Session {
    let token = PairingToken::new(TOKEN.to_owned()).unwrap();
    fixtures.trust_view.set_valid_token(token.clone());
    let intent = ConnectionIntent::builder()
        .connection_purpose(ConnectionPurpose::Control)
        .pairing_token(token)
        .build();
    let mut session = open_over(fixtures, ends, &intent).await;
    let request = format!(r#"{{"type":"pairingRequest","pairingToken":"{TOKEN}"}}"#);
    send(&mut session, &control_record(&request)).await;
    session
}

pub async fn open_blocked_pairing(fixtures: &Fixtures) -> Session {
    let mut session = open_token_session(fixtures).await;
    send_numbered(&mut session, 0..MORE_THAN_THE_QUEUE).await;
    session
}
