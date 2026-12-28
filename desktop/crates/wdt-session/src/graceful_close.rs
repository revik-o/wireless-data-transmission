use tokio::io::{AsyncRead, copy, sink};
use tokio::sync::watch;
use tokio::time::timeout;
use wdt_protocol::ProtocolTimeouts;

use crate::{CloseMode, CloseSignal, WriterEnd};

pub(crate) struct GracefulClose;

impl GracefulClose {
    pub(crate) async fn drain_until_peer_closes<Source: AsyncRead + Unpin>(source: &mut Source) {
        let _ = timeout(ProtocolTimeouts::PEER_END_AFTER_OWN_END, copy(source, &mut sink())).await;
    }

    pub(crate) async fn drain_while_the_writer_closes<Source: AsyncRead + Unpin>(
        source: &mut Source,
        close: &CloseSignal,
        writer_end: &mut watch::Receiver<Option<WriterEnd>>,
    ) {
        let mut discarded = sink();
        let mut reading = std::pin::pin!(copy(source, &mut discarded));
        let writing = async { writer_end.wait_for(Option::is_some).await.ok().and_then(|end| *end) };
        let draining = async {
            tokio::select! {
                biased;
                read = &mut reading => {
                    close.request(if read.is_ok() { CloseMode::PeerEnded } else { CloseMode::Abort });
                }
                end = writing => {
                    if end == Some(WriterEnd::DirectionEnded) {
                        let _ = timeout(ProtocolTimeouts::PEER_END_AFTER_OWN_END, reading).await;
                    }
                }
            }
        };
        tokio::select! {
            biased;
            () = close.evicted() => {}
            () = draining => {}
        }
    }
}

#[cfg(test)]
mod tests {
    use std::time::Duration;

    use tokio::io::{AsyncWriteExt, duplex};
    use tokio::time::Instant;

    use super::GracefulClose;

    #[tokio::test(start_paused = true)]
    async fn returns_when_the_peer_closes_and_gives_up_after_five_seconds_otherwise() {
        let (mut source, mut peer) = duplex(64);
        peer.write_all(b"late bytes").await.unwrap();
        drop(peer);
        let started = Instant::now();
        GracefulClose::drain_until_peer_closes(&mut source).await;
        assert_eq!(started.elapsed(), Duration::ZERO);

        let (mut source, _peer) = duplex(64);
        let started = Instant::now();
        GracefulClose::drain_until_peer_closes(&mut source).await;
        assert_eq!(started.elapsed(), Duration::from_secs(5));
    }
}
