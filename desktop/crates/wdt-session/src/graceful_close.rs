use std::time::Duration;

use tokio::io::{AsyncRead, copy, sink};
use tokio::time::timeout;

const DRAIN_PERIOD: Duration = Duration::from_secs(5);

pub(crate) struct GracefulClose;

impl GracefulClose {
    pub(crate) async fn drain_until_peer_closes<Source: AsyncRead + Unpin>(source: &mut Source) {
        let _ = timeout(DRAIN_PERIOD, copy(source, &mut sink())).await;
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
