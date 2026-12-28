use std::io;
use std::pin::Pin;
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::task::{Context, Poll};

use tokio::io::DuplexStream;
use tokio::io::{AsyncRead, AsyncWrite, ReadBuf, ReadHalf, WriteHalf, duplex, split};

use crate::conformance_tests::scripted_peer::DuplexEnd;
use crate::{AbortableSink, AbortableSource, FrameReader};

#[derive(Default)]
pub struct ObservedSocket {
    is_reset_requested: AtomicBool,
    open_halves: AtomicUsize,
    is_reading_broken: AtomicBool,
    is_writing_broken: AtomicBool,
}

impl ObservedSocket {
    pub fn is_gone(&self) -> bool {
        self.open_halves.load(Ordering::SeqCst) == 0
    }

    pub fn is_reset(&self) -> bool {
        self.is_gone() && self.is_reset_requested.load(Ordering::SeqCst)
    }

    pub fn break_reading(&self) {
        self.is_reading_broken.store(true, Ordering::SeqCst);
    }

    pub fn break_writing(&self) {
        self.is_writing_broken.store(true, Ordering::SeqCst);
    }
}

pub struct ObservedReader {
    half: ReadHalf<DuplexStream>,
    socket: Arc<ObservedSocket>,
}

pub struct ObservedWriter {
    half: WriteHalf<DuplexStream>,
    socket: Arc<ObservedSocket>,
}

pub fn observed_ends(
    capacity: usize,
) -> (
    FrameReader<ObservedReader>,
    ObservedWriter,
    DuplexEnd,
    Arc<ObservedSocket>,
) {
    let (near, far) = duplex(capacity);
    let (read_half, write_half) = split(near);
    let socket = Arc::new(ObservedSocket::default());
    socket.open_halves.store(2, Ordering::SeqCst);
    let reader = ObservedReader {
        half: read_half,
        socket: Arc::clone(&socket),
    };
    let writer = ObservedWriter {
        half: write_half,
        socket: Arc::clone(&socket),
    };
    (FrameReader::new(reader), writer, DuplexEnd::of(far), socket)
}

impl AsyncRead for ObservedReader {
    fn poll_read(
        mut self: Pin<&mut Self>,
        context: &mut Context<'_>,
        buffer: &mut ReadBuf<'_>,
    ) -> Poll<io::Result<()>> {
        let polled = Pin::new(&mut self.half).poll_read(context, buffer);
        assert!(
            polled.is_pending() || !self.socket.is_reading_broken.load(Ordering::SeqCst),
            "the source is broken"
        );
        polled
    }
}

impl AsyncWrite for ObservedWriter {
    fn poll_write(mut self: Pin<&mut Self>, context: &mut Context<'_>, bytes: &[u8]) -> Poll<io::Result<usize>> {
        assert!(
            !self.socket.is_writing_broken.load(Ordering::SeqCst),
            "the sink is broken"
        );
        Pin::new(&mut self.half).poll_write(context, bytes)
    }

    fn poll_flush(mut self: Pin<&mut Self>, context: &mut Context<'_>) -> Poll<io::Result<()>> {
        Pin::new(&mut self.half).poll_flush(context)
    }

    fn poll_shutdown(mut self: Pin<&mut Self>, context: &mut Context<'_>) -> Poll<io::Result<()>> {
        Pin::new(&mut self.half).poll_shutdown(context)
    }
}

impl AbortableSink for ObservedWriter {
    fn abort(self) {
        self.socket.is_reset_requested.store(true, Ordering::SeqCst);
    }
}

impl AbortableSource for ObservedReader {
    fn reset_when_closed(&self) {
        self.socket.is_reset_requested.store(true, Ordering::SeqCst);
    }
}

impl Drop for ObservedReader {
    fn drop(&mut self) {
        self.socket.open_halves.fetch_sub(1, Ordering::SeqCst);
    }
}

impl Drop for ObservedWriter {
    fn drop(&mut self) {
        self.socket.open_halves.fetch_sub(1, Ordering::SeqCst);
    }
}
