use std::io::{self, ErrorKind};
use std::net::Ipv4Addr;
use std::pin::Pin;
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::{Arc, Mutex, PoisonError};
use std::task::{Context, Poll};
use std::time::Duration;

use socket2::SockRef;
use tokio::io::{AsyncRead, AsyncReadExt, AsyncWrite, AsyncWriteExt, ReadBuf};
use tokio::net::tcp::{OwnedReadHalf, OwnedWriteHalf};
use tokio::net::{TcpListener, TcpSocket, TcpStream};
use tokio::sync::mpsc;
use tokio::time::{sleep, timeout};
use wdt_protocol::{ErrorCode, PresenceVisibility};

use crate::conformance_tests::scripted_peer::Fixtures;
use crate::incoming_connection::IncomingConnection;
use crate::session_harness::{alive_tasks, presence_intent, segment_of};
use crate::tcp_sink::TcpSink;
use crate::test_support::{FakeTrustView, key_pair, sample_device_hello};
use crate::{
    AbortableSink, AbortableSource, ConnectionIntent, EstablishedHandshake, ExpectedPeer, FrameReader,
    InitiatorHandshake, LocalTrustView, PeerStanding, SessionConnection, SessionError, TcpSocketOptions,
    TrustObservation,
};

const TIME_LIMIT: Duration = Duration::from_secs(30);
const PRECONDITION_LIMIT: Duration = Duration::from_secs(5);
const CONDITION_CHECK_INTERVAL: Duration = Duration::from_millis(10);
const FULL_AFTER_NOT_WRITABLE_FOR: Duration = Duration::from_millis(500);
const STRANGER: u8 = 10;
const RECEIVE_BUFFER_BYTES: u32 = 4_096;
const MEASURING_SEND_BUFFER_BYTES: usize = 4_096;
const LARGEST_MEASURABLE_PEER_BYTES: usize = 1 << 18;
const PEER_CAPACITY_MARGIN_BYTES: usize = 2_048;
const PAYLOAD_BYTES: usize = 1_000;
const FRAME_BYTES: usize = 2 + 1 + 12 + PAYLOAD_BYTES + 16;

#[derive(Clone, Copy, PartialEq)]
enum Question {
    AnsweredByTheSystem,
    AnsweredNo,
    Failing,
}

#[derive(Clone, Copy, PartialEq)]
enum Peer {
    ReadsNothing,
    EndsBeforeTheClose,
    EndsDuringTheWait,
    ReadsAfterTwoSeconds,
}

#[derive(Default)]
struct ServerSocketRecord {
    has_ended_the_direction: AtomicBool,
    accepted_bytes: AtomicUsize,
    linger_when_reset_was_asked: Mutex<Option<io::Result<Option<Duration>>>>,
}

struct RecordingSink {
    half: TcpSink,
    record: Arc<ServerSocketRecord>,
    question: Question,
}

impl AsyncWrite for RecordingSink {
    fn poll_write(mut self: Pin<&mut Self>, context: &mut Context<'_>, bytes: &[u8]) -> Poll<io::Result<usize>> {
        let written = Pin::new(&mut self.half).poll_write(context, bytes);
        if let Poll::Ready(Ok(count)) = &written {
            self.record.accepted_bytes.fetch_add(*count, Ordering::SeqCst);
        }
        written
    }

    fn poll_flush(mut self: Pin<&mut Self>, context: &mut Context<'_>) -> Poll<io::Result<()>> {
        Pin::new(&mut self.half).poll_flush(context)
    }

    fn poll_shutdown(mut self: Pin<&mut Self>, context: &mut Context<'_>) -> Poll<io::Result<()>> {
        self.record.has_ended_the_direction.store(true, Ordering::SeqCst);
        Pin::new(&mut self.half).poll_shutdown(context)
    }
}

impl AbortableSink for RecordingSink {
    fn abort(self) {
        self.half.abort();
    }

    fn prepare_for_a_stranger(&mut self) {
        self.half.prepare_for_a_stranger();
    }

    fn is_everything_acknowledged(&self) -> io::Result<bool> {
        match self.question {
            Question::AnsweredByTheSystem => self.half.is_everything_acknowledged(),
            Question::AnsweredNo => Ok(false),
            Question::Failing => Err(ErrorKind::Other.into()),
        }
    }
}

struct RecordingSource {
    half: OwnedReadHalf,
    record: Arc<ServerSocketRecord>,
}

impl AsyncRead for RecordingSource {
    fn poll_read(
        mut self: Pin<&mut Self>,
        context: &mut Context<'_>,
        buffer: &mut ReadBuf<'_>,
    ) -> Poll<io::Result<()>> {
        Pin::new(&mut self.half).poll_read(context, buffer)
    }
}

impl AbortableSource for RecordingSource {
    fn reset_when_closed(&self) {
        self.half.reset_when_closed();
        let linger = SockRef::from(AsRef::<TcpStream>::as_ref(&self.half)).linger();
        *self
            .record
            .linger_when_reset_was_asked
            .lock()
            .unwrap_or_else(PoisonError::into_inner) = Some(linger);
    }
}

async fn connected_pair() -> (TcpStream, TcpStream) {
    let listener = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).await.unwrap();
    let socket = TcpSocket::new_v4().unwrap();
    socket.set_recv_buffer_size(RECEIVE_BUFFER_BYTES).unwrap();
    let connecting = socket.connect(listener.local_addr().unwrap());
    let (client, accepted) = tokio::join!(connecting, listener.accept());
    (client.unwrap(), accepted.unwrap().0)
}

async fn most_bytes_a_peer_that_reads_nothing_takes() -> usize {
    let (_client, server) = connected_pair().await;
    SockRef::from(&server)
        .set_send_buffer_size(MEASURING_SEND_BUFFER_BYTES)
        .unwrap();
    let chunk = vec![0; FRAME_BYTES];
    let mut taken = 0;
    while taken <= LARGEST_MEASURABLE_PEER_BYTES
        && let Ok(writable) = timeout(FULL_AFTER_NOT_WRITABLE_FOR, server.writable()).await
    {
        writable.unwrap();
        match server.try_write(&chunk) {
            Ok(count) => taken += count,
            Err(error) => assert_eq!(error.kind(), ErrorKind::WouldBlock),
        }
    }
    taken
}

#[derive(bon::Builder)]
struct Established {
    session: SessionConnection,
    record: Arc<ServerSocketRecord>,
    peer_frames: FrameReader<OwnedReadHalf>,
    peer_sink: OwnedWriteHalf,
    tasks_without_a_connection: usize,
}

#[derive(bon::Builder)]
struct Served {
    client: TcpStream,
    record: Arc<ServerSocketRecord>,
    sessions: mpsc::Receiver<SessionConnection>,
    tasks_without_a_connection: usize,
}

async fn serve_a_connection(is_trusted: bool, question: Question) -> Served {
    let view = FakeTrustView::arc();
    view.set_visibility(PresenceVisibility::Everyone);
    if is_trusted {
        view.set_standing(key_pair(STRANGER).fingerprint(), PeerStanding::TrustedByPairing);
    }
    let context = Fixtures::with_view(view).context();
    let (client, server) = connected_pair().await;
    TcpSocketOptions::configure_session_socket(&server).unwrap();
    let record = Arc::new(ServerSocketRecord::default());
    let (read_half, write_half) = server.into_split();
    let (established, sessions) = mpsc::channel(1);
    let incoming = IncomingConnection::builder()
        .permit(
            context
                .connection_limits()
                .admit_connection(Ipv4Addr::LOCALHOST)
                .unwrap(),
        )
        .context(context)
        .local_device_hello(sample_device_hello())
        .frames(FrameReader::new(RecordingSource {
            half: read_half,
            record: Arc::clone(&record),
        }))
        .sink(RecordingSink {
            half: TcpSink::builder().half(Some(write_half)).build(),
            record: Arc::clone(&record),
            question,
        })
        .established(established)
        .build();
    let tasks_without_a_connection = alive_tasks();
    tokio::spawn(incoming.serve());
    Served::builder()
        .client(client)
        .record(record)
        .sessions(sessions)
        .tasks_without_a_connection(tasks_without_a_connection)
        .build()
}

async fn establish(is_trusted: bool, question: Question) -> Established {
    let mut served = serve_a_connection(is_trusted, question).await;
    let (answer, peer_frames, peer_sink) = handshake_as_the_peer(served.client, ConnectionIntent::control()).await;
    answer.unwrap();
    Established::builder()
        .session(served.sessions.recv().await.unwrap())
        .record(served.record)
        .peer_frames(peer_frames)
        .peer_sink(peer_sink)
        .tasks_without_a_connection(served.tasks_without_a_connection)
        .build()
}

async fn handshake_as_the_peer(
    client: TcpStream,
    connection_intent: ConnectionIntent,
) -> (
    Result<EstablishedHandshake, SessionError>,
    FrameReader<OwnedReadHalf>,
    OwnedWriteHalf,
) {
    let view = FakeTrustView::arc();
    view.set_static_key_pair(key_pair(STRANGER));
    view.set_standing(key_pair(2).fingerprint(), PeerStanding::TrustedByPairing);
    let trust_view: Arc<dyn LocalTrustView> = view;
    let expected_peer = ExpectedPeer::Fingerprint(key_pair(2).fingerprint());
    let (read_half, mut write_half) = client.into_split();
    let mut frames = FrameReader::new(read_half);
    let answer = InitiatorHandshake::builder()
        .expected_peer(expected_peer)
        .connection_intent(connection_intent)
        .local_device_hello(sample_device_hello())
        .trust_observation(TrustObservation::starting_now(&*trust_view, expected_peer))
        .trust_view(trust_view)
        .build()
        .run(&mut frames, &mut write_half)
        .await;
    (answer, frames, write_half)
}

async fn write_to_a_peer_that_reads_nothing(connection: &mut Established, record_count: usize) -> usize {
    let sent_bytes = record_count * FRAME_BYTES;
    let accepted_before = connection.record.accepted_bytes.load(Ordering::SeqCst);
    let accepted = || connection.record.accepted_bytes.load(Ordering::SeqCst) - accepted_before;
    let all_written = timeout(PRECONDITION_LIMIT, async {
        for _ in 0..record_count {
            connection.session.send_record(segment_of(PAYLOAD_BYTES)).await.unwrap();
        }
        while accepted() < sent_bytes {
            sleep(CONDITION_CHECK_INTERVAL).await;
        }
    })
    .await;
    assert!(
        all_written.is_ok(),
        "precondition not reached: a write is still in progress, our system accepted {} of {sent_bytes} bytes",
        accepted()
    );
    let mut peeked = vec![0; sent_bytes];
    let held_by_the_peer = connection.peer_frames.source_mut().peek(&mut peeked).await.unwrap();
    assert!(
        held_by_the_peer < sent_bytes,
        "precondition not reached: the peer's system already holds all {sent_bytes} bytes"
    );
    held_by_the_peer
}

async fn close_until_the_socket_is_gone(connection: &mut Established, peer: Peer) {
    if peer == Peer::EndsBeforeTheClose {
        connection.peer_sink.shutdown().await.unwrap();
    } else {
        connection.session.close_gracefully();
    }
    if peer == Peer::EndsDuringTheWait {
        sleep(Duration::from_secs(1)).await;
        assert!(alive_tasks() > connection.tasks_without_a_connection, "no wait");
        connection.peer_sink.shutdown().await.unwrap();
    }
    if peer == Peer::ReadsAfterTwoSeconds {
        sleep(Duration::from_secs(2)).await;
        return;
    }
    while alive_tasks() > connection.tasks_without_a_connection {
        sleep(CONDITION_CHECK_INTERVAL).await;
    }
}

fn assert_whether_a_zero_linger_was_set(record: &ServerSocketRecord, is_trusted: bool) {
    let linger = record
        .linger_when_reset_was_asked
        .lock()
        .unwrap_or_else(PoisonError::into_inner)
        .take();
    if is_trusted {
        assert!(linger.is_none(), "a reset was asked for a trusted device: {linger:?}");
    } else {
        assert!(
            matches!(linger, Some(Ok(Some(Duration::ZERO)))),
            "no reset: our side did not set a zero linger before the close: {linger:?}"
        );
    }
}

async fn assert_what_a_peer_reads_after_the_close(is_trusted: bool, peer: Peer, question: Question) {
    let peer_takes_at_most = most_bytes_a_peer_that_reads_nothing_takes().await;
    assert!(
        peer_takes_at_most <= LARGEST_MEASURABLE_PEER_BYTES,
        "precondition not reached: a peer that reads nothing takes more than {LARGEST_MEASURABLE_PEER_BYTES} bytes"
    );
    let record_count = (peer_takes_at_most + PEER_CAPACITY_MARGIN_BYTES).div_ceil(FRAME_BYTES);
    let sent_bytes = record_count * FRAME_BYTES;
    let mut connection = establish(is_trusted, question).await;
    let held_by_the_peer = write_to_a_peer_that_reads_nothing(&mut connection, record_count).await;

    close_until_the_socket_is_gone(&mut connection, peer).await;
    assert_whether_a_zero_linger_was_set(&connection.record, is_trusted);
    let has_ended = connection.record.has_ended_the_direction.load(Ordering::SeqCst);
    if is_trusted {
        assert!(has_ended, "the direction of a trusted device was not ended");
    } else if peer == Peer::EndsBeforeTheClose || question != Question::AnsweredByTheSystem {
        assert!(!has_ended, "the direction of a stranger was ended without a yes");
    }
    let mut received = Vec::new();
    let read = connection.peer_frames.source_mut().read_to_end(&mut received).await;

    let measured = format!(
        "the peer takes at most {peer_takes_at_most} bytes and held {held_by_the_peer} before the close, \
         we wrote {sent_bytes}, it read {}, then {read:?}",
        received.len()
    );
    if is_trusted || peer == Peer::ReadsAfterTwoSeconds {
        assert!(read.is_ok() && received.len() == sent_bytes, "{measured}");
    } else {
        let is_reset = read
            .as_ref()
            .is_err_and(|error| matches!(error.kind(), ErrorKind::ConnectionReset | ErrorKind::ConnectionAborted));
        assert!(
            is_reset && received.len() < sent_bytes,
            "no reset, although a zero linger was set while bytes were still on our side: {measured}"
        );
    }
}

async fn within_the_time_limit(is_trusted: bool, peer: Peer, question: Question) {
    timeout(
        TIME_LIMIT,
        assert_what_a_peer_reads_after_the_close(is_trusted, peer, question),
    )
    .await
    .expect("the connection was not closed or the peer did not reach its end");
}

#[tokio::test]
async fn a_stranger_that_reads_nothing_gets_a_reset_over_tcp_when_we_close() {
    within_the_time_limit(false, Peer::ReadsNothing, Question::AnsweredByTheSystem).await;
}

#[tokio::test]
async fn a_stranger_that_reads_nothing_gets_a_reset_over_tcp_after_ending_the_direction_first() {
    within_the_time_limit(false, Peer::EndsBeforeTheClose, Question::AnsweredByTheSystem).await;
}

#[tokio::test]
async fn a_stranger_that_ends_its_direction_during_the_wait_gets_a_reset_over_tcp() {
    within_the_time_limit(false, Peer::EndsDuringTheWait, Question::AnsweredNo).await;
}

#[tokio::test]
async fn a_failing_question_to_the_system_means_a_reset_over_tcp() {
    within_the_time_limit(false, Peer::ReadsNothing, Question::Failing).await;
}

#[tokio::test]
async fn an_honest_stranger_that_reads_after_two_seconds_gets_every_byte_and_the_end_over_tcp() {
    within_the_time_limit(false, Peer::ReadsAfterTwoSeconds, Question::AnsweredByTheSystem).await;
}

async fn assert_how_a_refused_stranger_is_closed(question: Question) {
    let served = serve_a_connection(false, question).await;
    let (answer, mut peer_frames, _peer_sink) = handshake_as_the_peer(served.client, presence_intent()).await;
    assert!(
        matches!(answer, Err(SessionError::RefusedByPeer(ErrorCode::UntrustedPeer))),
        "precondition not reached: the connection was not refused"
    );

    let mut received = Vec::new();
    let read = peer_frames.source_mut().read_to_end(&mut received).await;

    let has_ended = served.record.has_ended_the_direction.load(Ordering::SeqCst);
    if question == Question::AnsweredByTheSystem {
        assert!(
            read.is_ok() && has_ended,
            "no normal end after a yes: {read:?}, {has_ended}"
        );
    } else {
        let is_reset = read
            .as_ref()
            .is_err_and(|error| matches!(error.kind(), ErrorKind::ConnectionReset | ErrorKind::ConnectionAborted));
        assert!(is_reset && !has_ended, "no reset without a yes: {read:?}, {has_ended}");
    }
    while alive_tasks() > served.tasks_without_a_connection {
        sleep(CONDITION_CHECK_INTERVAL).await;
    }
    assert_whether_a_zero_linger_was_set(&served.record, false);
}

#[tokio::test]
async fn a_refused_stranger_gets_the_end_over_tcp_on_a_yes_and_a_reset_without_one() {
    for question in [Question::AnsweredByTheSystem, Question::Failing] {
        timeout(TIME_LIMIT, assert_how_a_refused_stranger_is_closed(question))
            .await
            .expect("the refused connection was not closed or the peer did not reach its end");
    }
}

#[tokio::test]
async fn a_trusted_device_reads_every_byte_over_tcp_after_we_close() {
    within_the_time_limit(true, Peer::ReadsNothing, Question::AnsweredByTheSystem).await;
}

#[tokio::test]
async fn a_trusted_device_reads_every_byte_over_tcp_after_ending_the_direction_first() {
    within_the_time_limit(true, Peer::EndsBeforeTheClose, Question::AnsweredByTheSystem).await;
}
