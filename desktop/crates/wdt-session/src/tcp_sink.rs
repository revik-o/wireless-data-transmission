use std::io;
use std::pin::Pin;
use std::task::{Context, Poll};

use socket2::SockRef;
use tokio::io::AsyncWrite;
use tokio::net::TcpStream;
use tokio::net::tcp::OwnedWriteHalf;

use crate::AbortableSink;
use crate::send_acknowledgement::{PlatformSendAcknowledgement, PlatformSendAcknowledgementQuery};

pub(crate) const STRANGER_SEND_BUFFER_BYTES: usize = 8 * 1024;

#[derive(bon::Builder)]
pub(crate) struct TcpSink {
    #[builder(required)]
    half: Option<OwnedWriteHalf>,
    #[builder(skip)]
    written_bytes: u64,
    #[builder(skip)]
    is_for_a_stranger: bool,
    #[builder(skip)]
    is_send_buffer_unbounded: bool,
}

impl TcpSink {
    fn half(&mut self) -> io::Result<Pin<&mut OwnedWriteHalf>> {
        self.half
            .as_mut()
            .map(Pin::new)
            .ok_or_else(|| io::ErrorKind::NotConnected.into())
    }

    #[cfg(all(test, target_os = "windows"))]
    pub(crate) fn stream(&self) -> Option<&TcpStream> {
        self.half.as_ref().map(AsRef::as_ref)
    }

    fn reset(&mut self) {
        if let Some(half) = self.half.take() {
            let _ = AsRef::<TcpStream>::as_ref(&half).set_zero_linger();
            half.forget();
        }
    }

    fn prepare_for_a_stranger_by(&mut self, bound_the_send_buffer: impl FnOnce(&SockRef<'_>) -> io::Result<()>) {
        self.is_for_a_stranger = true;
        if let Some(half) = &self.half {
            let socket = SockRef::from(AsRef::<TcpStream>::as_ref(half));
            self.is_send_buffer_unbounded = bound_the_send_buffer(&socket).is_err();
        }
    }
}

impl AsyncWrite for TcpSink {
    fn poll_write(mut self: Pin<&mut Self>, context: &mut Context<'_>, bytes: &[u8]) -> Poll<io::Result<usize>> {
        let written = self.half()?.poll_write(context, bytes);
        if let Poll::Ready(Ok(count)) = &written {
            self.written_bytes += *count as u64;
        }
        written
    }

    fn poll_flush(mut self: Pin<&mut Self>, context: &mut Context<'_>) -> Poll<io::Result<()>> {
        self.half()?.poll_flush(context)
    }

    fn poll_shutdown(mut self: Pin<&mut Self>, context: &mut Context<'_>) -> Poll<io::Result<()>> {
        self.half()?.poll_shutdown(context)
    }
}

impl AbortableSink for TcpSink {
    fn abort(mut self) {
        self.reset();
    }

    fn prepare_for_a_stranger(&mut self) {
        self.prepare_for_a_stranger_by(|socket| socket.set_send_buffer_size(STRANGER_SEND_BUFFER_BYTES));
    }

    fn is_everything_acknowledged(&self) -> io::Result<bool> {
        match &self.half {
            Some(_) if self.is_send_buffer_unbounded => Err(io::ErrorKind::Unsupported.into()),
            Some(half) => PlatformSendAcknowledgementQuery::is_everything_acknowledged(half, self.written_bytes),
            None => Err(io::ErrorKind::NotConnected.into()),
        }
    }
}

impl Drop for TcpSink {
    fn drop(&mut self) {
        if self.is_for_a_stranger {
            self.reset();
        }
    }
}

#[cfg(test)]
mod tests {
    use std::io::ErrorKind;
    use std::net::Ipv4Addr;
    use std::time::Duration;

    use socket2::SockRef;
    use tokio::io::{AsyncReadExt, AsyncWriteExt};
    use tokio::net::{TcpListener, TcpStream};
    use tokio::time::timeout;

    use super::{STRANGER_SEND_BUFFER_BYTES, TcpSink};
    use crate::AbortableSink;

    const EVENT_LIMIT: Duration = Duration::from_secs(5);
    const QUIET_PERIOD: Duration = Duration::from_millis(200);

    async fn connected_pair() -> (TcpStream, TcpStream) {
        let listener = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).await.unwrap();
        let connecting = TcpStream::connect(listener.local_addr().unwrap());
        let (client, accepted) = tokio::join!(connecting, listener.accept());
        (client.unwrap(), accepted.unwrap().0)
    }

    #[tokio::test]
    async fn counts_every_byte_that_the_system_accepts() {
        let (client, _server) = connected_pair().await;
        let (_read_half, write_half) = client.into_split();
        let mut sink = TcpSink::builder().half(Some(write_half)).build();

        sink.write_all(&[7; 19]).await.unwrap();
        sink.write_all(&[7; 4_000]).await.unwrap();

        assert_eq!(sink.written_bytes, 4_019);
    }

    #[tokio::test]
    async fn bounds_the_send_buffer_only_for_a_stranger() {
        let (client, _server) = connected_pair().await;
        let default_bytes = SockRef::from(&client).send_buffer_size().unwrap();
        let (read_half, write_half) = client.into_split();
        let mut sink = TcpSink::builder().half(Some(write_half)).build();
        let buffer_bytes = || SockRef::from(read_half.as_ref()).send_buffer_size().unwrap();
        assert_eq!(buffer_bytes(), default_bytes);

        sink.prepare_for_a_stranger();

        assert!(buffer_bytes() <= 2 * STRANGER_SEND_BUFFER_BYTES, "{}", buffer_bytes());
        assert!(default_bytes > 2 * STRANGER_SEND_BUFFER_BYTES, "{default_bytes}");
    }

    #[tokio::test]
    async fn a_send_buffer_that_could_not_be_bounded_never_gives_a_yes() {
        let (client, _server) = connected_pair().await;
        let (_read_half, write_half) = client.into_split();
        let mut sink = TcpSink::builder().half(Some(write_half)).build();
        sink.prepare_for_a_stranger();
        assert!(matches!(sink.is_everything_acknowledged(), Ok(true)));

        sink.prepare_for_a_stranger_by(|_| Err(ErrorKind::Other.into()));

        assert!(sink.is_everything_acknowledged().is_err());
    }

    #[tokio::test]
    async fn only_a_dropped_sink_of_a_stranger_leaves_the_direction_open() {
        for is_for_a_stranger in [false, true] {
            let (client, mut server) = connected_pair().await;
            let (read_half, write_half) = client.into_split();
            let mut sink = TcpSink::builder().half(Some(write_half)).build();
            if is_for_a_stranger {
                sink.prepare_for_a_stranger();
            }

            drop(sink);

            let mut byte = [0];
            if is_for_a_stranger {
                let read = timeout(QUIET_PERIOD, server.read(&mut byte)).await;
                assert!(read.is_err(), "the direction was ended: {read:?}");
                drop(read_half);
                let after_the_close = timeout(EVENT_LIMIT, server.read(&mut byte)).await.unwrap();
                assert_eq!(after_the_close.unwrap_err().kind(), ErrorKind::ConnectionReset);
            } else {
                let read = timeout(EVENT_LIMIT, server.read(&mut byte)).await;
                assert_eq!(read.unwrap().unwrap(), 0);
            }
        }
    }

    #[tokio::test]
    async fn an_aborted_sink_resets_the_connection_without_a_graceful_close_first() {
        let (client, mut server) = connected_pair().await;
        let (read_half, write_half) = client.into_split();

        TcpSink::builder().half(Some(write_half)).build().abort();
        drop(read_half);

        let mut received = Vec::new();
        let error = timeout(EVENT_LIMIT, server.read_to_end(&mut received))
            .await
            .unwrap()
            .unwrap_err();
        assert_eq!(error.kind(), ErrorKind::ConnectionReset);
    }
}
