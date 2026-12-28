use std::time::Duration;

use tokio::io::{AsyncRead, AsyncWriteExt, copy, sink as sink_of_discarded_bytes};
use tokio::sync::watch;
use tokio::task::unconstrained;
use tokio::time::{Instant, sleep, timeout, timeout_at};
use wdt_protocol::ProtocolTimeouts;

use crate::{AbortableSink, CloseMode, CloseSignal, WriterEnd};

const ACKNOWLEDGEMENT_CHECK_INTERVAL: Duration = Duration::from_millis(20);

pub(crate) struct GracefulClose;

impl GracefulClose {
    pub(crate) async fn drain_until_peer_closes<Source: AsyncRead + Unpin>(source: &mut Source) {
        let _ = timeout(
            ProtocolTimeouts::PEER_END_AFTER_OWN_END,
            copy(source, &mut sink_of_discarded_bytes()),
        )
        .await;
    }

    pub(crate) async fn is_acknowledged_by<Sink: AbortableSink>(sink: &mut Sink, deadline: Instant) -> bool {
        let asking = async move {
            while !matches!(sink.is_everything_acknowledged(), Ok(true)) {
                sleep(ACKNOWLEDGEMENT_CHECK_INTERVAL).await;
            }
        };
        timeout_at(deadline, asking).await.is_ok()
    }

    pub(crate) async fn close_a_stranger<Source: AsyncRead + Unpin, Sink: AbortableSink>(
        source: &mut Source,
        sink: &mut Sink,
    ) {
        let peer_end_deadline = Instant::now() + ProtocolTimeouts::PEER_END_AFTER_OWN_END;
        let mut discarded = sink_of_discarded_bytes();
        let mut reading = std::pin::pin!(copy(source, &mut discarded));
        let closing = async move {
            tokio::select! {
                biased;
                _ = &mut reading => {}
                is_acknowledged = Self::is_acknowledged_by(sink, peer_end_deadline) => {
                    if is_acknowledged && sink.shutdown().await.is_ok() {
                        let _ = reading.await;
                    }
                }
            }
        };
        let _ = timeout_at(peer_end_deadline, closing).await;
    }

    pub(crate) async fn drain_while_the_writer_closes<Source: AsyncRead + Unpin>(
        source: &mut Source,
        close: &CloseSignal,
        writer_end: &mut watch::Receiver<Option<WriterEnd>>,
    ) {
        let mut discarded = sink_of_discarded_bytes();
        let mut reading = std::pin::pin!(copy(source, &mut discarded));
        let writing = unconstrained(async { writer_end.wait_for(Option::is_some).await.ok().and_then(|end| *end) });
        let draining = async {
            tokio::select! {
                biased;
                read = &mut reading => {
                    close.request(if read.is_ok() { CloseMode::PeerEnded } else { CloseMode::Abort });
                }
                end = writing => {
                    if let Some(WriterEnd::DirectionEnded(peer_end_deadline)) = end {
                        let _ = timeout_at(peer_end_deadline, reading).await;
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

    use tokio::io::{AsyncWriteExt, duplex, repeat};
    use tokio::sync::watch;
    use tokio::time::{Instant, advance};

    use super::GracefulClose;
    use crate::observed_transport::{Acknowledgement, observed_ends};
    use crate::stranger_tests::run_ready_tasks;
    use crate::test_support::{FakeTrustView, fingerprint_of_key_seed};
    use crate::{CloseSignal, PeerStanding, SessionStanding, WriterEnd};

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

    fn close_signal_of_a_stranger() -> CloseSignal {
        let standing = SessionStanding::builder()
            .trust_view(FakeTrustView::arc())
            .remote_fingerprint(fingerprint_of_key_seed(9))
            .admitted_standing(PeerStanding::Unknown)
            .identity_generation(0)
            .revocation_count(0)
            .build();
        CloseSignal::builder().standing(standing).build()
    }

    #[tokio::test(start_paused = true)]
    async fn the_limit_of_five_seconds_holds_although_bytes_of_the_stranger_never_stop() {
        let (_frames, mut sink, _peer_end, socket) = observed_ends(64);
        socket.set_acknowledgement(Acknowledgement::Never);
        let refused = tokio::spawn(async move {
            GracefulClose::close_a_stranger(&mut repeat(7), &mut sink).await;
        });
        let (writer_end, mut writer_end_receiver) = watch::channel(None);
        let deadline = Instant::now() + Duration::from_secs(5);
        writer_end.send(Some(WriterEnd::DirectionEnded(deadline))).unwrap();
        let close = close_signal_of_a_stranger();
        let session = tokio::spawn(async move {
            GracefulClose::drain_while_the_writer_closes(&mut repeat(7), &close, &mut writer_end_receiver).await;
        });
        run_ready_tasks().await;

        advance(Duration::from_millis(4_999)).await;
        run_ready_tasks().await;
        assert!(!refused.is_finished() && !session.is_finished());
        advance(Duration::from_millis(2)).await;
        run_ready_tasks().await;

        assert!(refused.is_finished(), "a refused connection is still open");
        assert!(session.is_finished(), "a session is still open");
    }
}
