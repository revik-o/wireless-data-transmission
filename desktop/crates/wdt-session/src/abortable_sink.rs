use tokio::io::AsyncWrite;
use tokio::net::TcpStream;
use tokio::net::tcp::OwnedWriteHalf;

pub trait AbortableSink: AsyncWrite + Unpin + Send + 'static {
    fn abort(self);
}

impl AbortableSink for OwnedWriteHalf {
    fn abort(self) {
        let _ = AsRef::<TcpStream>::as_ref(&self).set_zero_linger();
        self.forget();
    }
}

#[cfg(test)]
impl<Stream: AsyncWrite + tokio::io::AsyncRead + Unpin + Send + 'static> AbortableSink
    for tokio::io::WriteHalf<Stream>
{
    fn abort(self) {}
}

#[cfg(test)]
mod tests {
    use std::io::ErrorKind;

    use tokio::io::AsyncReadExt;
    use tokio::net::{TcpListener, TcpStream};

    use super::AbortableSink;

    #[tokio::test]
    async fn an_aborted_half_resets_the_connection_without_a_graceful_close_first() {
        let listener = TcpListener::bind((std::net::Ipv4Addr::LOCALHOST, 0)).await.unwrap();
        let connecting = TcpStream::connect(listener.local_addr().unwrap());
        let (client, (mut server, _)) = tokio::join!(async { connecting.await.unwrap() }, async {
            listener.accept().await.unwrap()
        });
        let (read_half, write_half) = client.into_split();

        write_half.abort();
        drop(read_half);

        let mut received = Vec::new();
        let error = server.read_to_end(&mut received).await.unwrap_err();
        assert_eq!(error.kind(), ErrorKind::ConnectionReset);
    }
}
