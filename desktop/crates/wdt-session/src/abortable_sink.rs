use std::io;

use tokio::io::AsyncWrite;

pub trait AbortableSink: AsyncWrite + Unpin + Send + 'static {
    fn abort(self);

    fn prepare_for_a_stranger(&mut self);

    fn is_everything_acknowledged(&self) -> io::Result<bool>;
}

#[cfg(test)]
impl<Stream: AsyncWrite + tokio::io::AsyncRead + Unpin + Send + 'static> AbortableSink
    for tokio::io::WriteHalf<Stream>
{
    fn abort(self) {}

    fn prepare_for_a_stranger(&mut self) {}

    fn is_everything_acknowledged(&self) -> io::Result<bool> {
        Ok(true)
    }
}
