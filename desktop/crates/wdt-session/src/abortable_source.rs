use tokio::io::AsyncRead;
use tokio::net::TcpStream;
use tokio::net::tcp::OwnedReadHalf;

pub trait AbortableSource: AsyncRead + Unpin + Send + 'static {
    fn reset_when_closed(&self);
}

impl AbortableSource for OwnedReadHalf {
    fn reset_when_closed(&self) {
        let _ = AsRef::<TcpStream>::as_ref(self).set_zero_linger();
    }
}

#[cfg(test)]
impl<Stream: AsyncRead + tokio::io::AsyncWrite + Unpin + Send + 'static> AbortableSource
    for tokio::io::ReadHalf<Stream>
{
    fn reset_when_closed(&self) {}
}

#[cfg(all(test, target_os = "linux"))]
mod tests {
    use std::io::ErrorKind;
    use std::net::Ipv4Addr;
    use std::time::Duration;

    use tokio::io::{AsyncReadExt, AsyncWriteExt, Interest};
    use tokio::net::{TcpListener, TcpStream};
    use tokio::time::timeout;

    use super::AbortableSource;

    #[tokio::test]
    async fn a_half_that_is_reset_when_closed_resets_a_connection_whose_own_direction_had_ended() {
        for is_reset in [false, true] {
            let listener = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).await.unwrap();
            let connecting = TcpStream::connect(listener.local_addr().unwrap());
            let (client, (mut server, _)) = tokio::join!(async { connecting.await.unwrap() }, async {
                listener.accept().await.unwrap()
            });
            let (read_half, mut write_half) = client.into_split();
            write_half.shutdown().await.unwrap();
            let mut received = Vec::new();
            timeout(Duration::from_secs(5), server.read_to_end(&mut received))
                .await
                .unwrap()
                .unwrap();

            if is_reset {
                read_half.reset_when_closed();
            }
            drop((read_half, write_half));

            if is_reset {
                timeout(Duration::from_secs(5), server.ready(Interest::ERROR))
                    .await
                    .expect("no reset arrived")
                    .unwrap();
                assert_eq!(server.take_error().unwrap().unwrap().kind(), ErrorKind::BrokenPipe);
            } else {
                assert!(server.take_error().unwrap().is_none());
                server.write_all(b"late").await.unwrap();
            }
        }
    }
}
