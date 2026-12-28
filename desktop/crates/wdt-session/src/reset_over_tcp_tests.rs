use std::io::ErrorKind;
use std::net::{SocketAddr, SocketAddrV4};
use std::sync::Arc;
use std::time::Duration;

use futures::StreamExt;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::TcpSocket;
use tokio::net::tcp::{OwnedReadHalf, OwnedWriteHalf};
use tokio::time::{sleep, timeout};
use wdt_protocol::PresenceVisibility;

use crate::conformance_tests::scripted_peer::Fixtures;
use crate::session_harness::{alive_tasks, segment_of};
use crate::test_support::{FakeInterfaceSource, FakeTrustView, key_pair, sample_device_hello};
use crate::{
    ConnectionIntent, ExpectedPeer, FrameReader, InitiatorHandshake, LocalTrustView, PeerStanding, SessionListener,
    TrustObservation,
};

const TIME_LIMIT: Duration = Duration::from_secs(20);
const CONDITION_CHECK_INTERVAL: Duration = Duration::from_millis(10);
const STRANGER: u8 = 10;
const RECEIVE_BUFFER_BYTES: u32 = 4_096;
const RECORD_COUNT: usize = 3;
const PAYLOAD_BYTES: usize = 16_000;
const FRAME_BYTES: usize = 2 + 1 + 12 + PAYLOAD_BYTES + 16;

async fn connect_reading_nothing(address: SocketAddrV4) -> (FrameReader<OwnedReadHalf>, OwnedWriteHalf) {
    let view = FakeTrustView::arc();
    view.set_static_key_pair(key_pair(STRANGER));
    let trust_view: Arc<dyn LocalTrustView> = view;
    let expected_peer = ExpectedPeer::Fingerprint(key_pair(2).fingerprint());
    let socket = TcpSocket::new_v4().unwrap();
    socket.set_recv_buffer_size(RECEIVE_BUFFER_BYTES).unwrap();
    let stream = socket.connect(SocketAddr::V4(address)).await.unwrap();
    let (read_half, mut write_half) = stream.into_split();
    let mut frames = FrameReader::new(read_half);
    InitiatorHandshake::builder()
        .expected_peer(expected_peer)
        .connection_intent(ConnectionIntent::control())
        .local_device_hello(sample_device_hello())
        .trust_observation(TrustObservation::starting_now(&*trust_view, expected_peer))
        .trust_view(trust_view)
        .build()
        .run(&mut frames, &mut write_half)
        .await
        .unwrap();
    (frames, write_half)
}

async fn assert_what_a_peer_reads_after_the_close(is_trusted: bool, ends_before_the_close: bool) {
    let case = format!("trusted: {is_trusted}, ends before the close: {ends_before_the_close}");
    let view = FakeTrustView::arc();
    view.set_visibility(PresenceVisibility::Everyone);
    if is_trusted {
        view.set_standing(key_pair(STRANGER).fingerprint(), PeerStanding::TrustedByPairing);
    }
    let listener = SessionListener::builder()
        .announced_port(0)
        .local_device_hello(sample_device_hello())
        .context(Fixtures::with_view(view).context())
        .interface_source(FakeInterfaceSource::loopback_only())
        .binds_loopback(true)
        .build();
    let running = listener.start();
    let mut listening = running.listening_addresses();
    let address = listening.wait_for(|addresses| !addresses.is_empty()).await.unwrap()[0];
    let tasks_without_a_connection = alive_tasks();
    let mut accepted = running.subscribe();
    let (mut frames, mut sink) = connect_reading_nothing(address).await;
    let session = accepted.next().await.unwrap();
    for _ in 0..RECORD_COUNT {
        session.send_record(segment_of(PAYLOAD_BYTES)).await.unwrap();
    }
    frames.source_mut().peek(&mut [0]).await.unwrap();

    if ends_before_the_close {
        sink.shutdown().await.unwrap();
    } else {
        session.close_gracefully();
    }
    while alive_tasks() > tasks_without_a_connection {
        sleep(CONDITION_CHECK_INTERVAL).await;
    }
    let mut received = Vec::new();
    let read = frames.source_mut().read_to_end(&mut received).await;

    if is_trusted {
        assert!(read.is_ok(), "{case}: {read:?}");
        assert_eq!(received.len(), RECORD_COUNT * FRAME_BYTES, "{case}");
    } else {
        let kind = read.expect_err(&case).kind();
        assert!(
            matches!(kind, ErrorKind::ConnectionReset | ErrorKind::ConnectionAborted),
            "{case}: {kind:?}"
        );
        assert!(received.len() < RECORD_COUNT * FRAME_BYTES, "{case}");
    }
}

#[tokio::test]
async fn a_stranger_that_reads_nothing_gets_a_reset_over_tcp_and_a_trusted_device_every_byte() {
    for is_trusted in [false, true] {
        for ends_before_the_close in [false, true] {
            timeout(
                TIME_LIMIT,
                assert_what_a_peer_reads_after_the_close(is_trusted, ends_before_the_close),
            )
            .await
            .expect("the connection was not closed or the peer did not reach its end");
        }
    }
}
