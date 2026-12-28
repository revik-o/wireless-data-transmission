use tokio::io::AsyncWriteExt;
use tokio::sync::{mpsc, watch};
use tokio::time::{Instant, sleep_until};
use wdt_crypto::TransportCipher;
use wdt_protocol::{ControlMessage, ErrorCode, ProtocolTimeouts, Record, TransferCancel, TransferCancelReason};

use crate::{
    AbortableSink, Binding, CloseMode, CloseSignal, FrameWriter, GracefulClose, RecordCodec, SessionActivity,
    SessionBinding, SessionError, SessionStanding, TransportFailure,
};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum WriterEnd {
    DirectionEnded(Instant),
    Reset(Option<TransportFailure>),
}

#[derive(bon::Builder)]
pub(crate) struct SessionWriter<Sink> {
    sink: Sink,
    cipher: TransportCipher,
    commands: mpsc::Receiver<Record>,
    close: CloseSignal,
    binding: SessionBinding,
    activity: watch::Receiver<SessionActivity>,
    end: watch::Sender<Option<WriterEnd>>,
    standing: SessionStanding,
    #[builder(skip)]
    has_cut_a_write: bool,
}

impl<Sink: AbortableSink> SessionWriter<Sink> {
    pub(crate) async fn run(mut self) {
        let end = match self.write_until_closed().await {
            Ok(end) => end,
            Err(error) => WriterEnd::Reset(Some(error.transport_failure())),
        };
        self.end.send_replace(Some(end));
        if !matches!(end, WriterEnd::DirectionEnded(_)) {
            self.sink.abort();
        }
    }

    async fn write_until_closed(&mut self) -> Result<WriterEnd, SessionError> {
        let close = self.close.clone();
        let mut last_sent_at = Instant::now();
        loop {
            let ping_deadline = last_sent_at + self.activity.borrow().ping_interval();
            tokio::select! {
                biased;
                () = close.requested() => return self.close_down().await,
                record = self.commands.recv() => match record {
                    Some(_) if self.standing.is_lost() => close.request(CloseMode::Revocation),
                    Some(record) => {
                        self.write(&record).await?;
                        last_sent_at = Instant::now();
                    }
                    None => close.request(CloseMode::Graceful(None)),
                },
                () = sleep_until(ping_deadline) => {
                    self.write(&Record::Ping).await?;
                    last_sent_at = Instant::now();
                }
                changed = self.activity.changed() => {
                    if changed.is_err() {
                        close.request(CloseMode::Graceful(None));
                    }
                }
            }
        }
    }

    async fn close_down(&mut self) -> Result<WriterEnd, SessionError> {
        self.commands.close();
        loop {
            if self.close.is_evicted() {
                return Ok(WriterEnd::Reset(None));
            }
            match self.close.mode() {
                Some(CloseMode::Graceful(last_record)) => {
                    let queued = self.commands.try_recv().ok();
                    if self.standing.is_lost() {
                        self.close.request(CloseMode::Revocation);
                    } else if let Some(record) = queued {
                        self.write(&record).await?;
                    } else if self.write_all_of(last_record).await? {
                        return self.end_direction().await;
                    }
                }
                Some(CloseMode::Revocation) => {
                    if self.write_closing_records().await? {
                        return self.end_direction().await;
                    }
                }
                Some(CloseMode::PeerEnded) if !self.has_cut_a_write => return self.end_direction().await,
                Some(CloseMode::PeerEnded | CloseMode::Abort) | None => return Ok(WriterEnd::Reset(None)),
            }
        }
    }

    async fn write_closing_records(&mut self) -> Result<bool, SessionError> {
        if let (true, Binding::Transfer(transfer_identifier)) =
            (self.close.is_transfer_cancel_due(), self.binding.current())
        {
            let cancel = TransferCancel {
                transfer_identifier,
                reason: TransferCancelReason::UserRequested,
            };
            let record = RecordCodec::control_record(&ControlMessage::TransferCancel(cancel))?;
            if !self.write(&record).await? {
                return Ok(false);
            }
        }
        let error = RecordCodec::error_record(ErrorCode::UntrustedPeer)?;
        self.write(&error).await
    }

    async fn write_all_of(&mut self, last_record: Option<Record>) -> Result<bool, SessionError> {
        match last_record {
            Some(record) => self.write(&record).await,
            None => Ok(true),
        }
    }

    async fn end_direction(&mut self) -> Result<WriterEnd, SessionError> {
        let peer_end_deadline = Instant::now() + ProtocolTimeouts::PEER_END_AFTER_OWN_END;
        if self.close.is_of_a_stranger() {
            let is_acknowledged = tokio::select! {
                biased;
                () = self.close.cuts_the_write() => false,
                is_acknowledged = GracefulClose::is_acknowledged_by(&mut self.sink, peer_end_deadline) => {
                    is_acknowledged
                }
            };
            if !is_acknowledged {
                return Ok(WriterEnd::Reset(None));
            }
        }
        self.sink.shutdown().await?;
        Ok(WriterEnd::DirectionEnded(peer_end_deadline))
    }

    async fn write(&mut self, record: &Record) -> Result<bool, SessionError> {
        let frame = RecordCodec::seal(&mut self.cipher, record)?;
        let started_at = Instant::now();
        let is_written = tokio::select! {
            biased;
            () = self.close.cuts_the_write() => false,
            () = self.close.write_time_passed(started_at) => return Err(SessionError::WriteStall),
            written = FrameWriter::write_frame(&mut self.sink, &frame) => {
                written?;
                true
            }
        };
        self.has_cut_a_write |= !is_written;
        Ok(is_written)
    }
}

#[cfg(test)]
mod tests {
    use std::pin::Pin;
    use std::sync::Arc;
    use std::sync::atomic::{AtomicBool, Ordering};
    use std::task::{Context, Poll};
    use std::time::Duration;

    use tokio::io::{AsyncWrite, DuplexStream, duplex};
    use tokio::sync::{mpsc, watch};
    use tokio::time::{Instant, sleep, timeout};
    use wdt_protocol::{ProtocolTimeouts, Record};

    use super::{SessionWriter, WriterEnd};
    use crate::test_support::{FakeTrustView, fingerprint_of_key_seed, finished_sessions};
    use crate::{
        AbortableSink, CloseMode, CloseSignal, PeerStanding, SessionActivity, SessionBinding, SessionStanding,
        TransportFailure,
    };

    struct RecordingSink {
        stream: DuplexStream,
        is_aborted: Arc<AtomicBool>,
    }

    impl AsyncWrite for RecordingSink {
        fn poll_write(
            mut self: Pin<&mut Self>,
            context: &mut Context<'_>,
            bytes: &[u8],
        ) -> Poll<std::io::Result<usize>> {
            Pin::new(&mut self.stream).poll_write(context, bytes)
        }

        fn poll_flush(mut self: Pin<&mut Self>, context: &mut Context<'_>) -> Poll<std::io::Result<()>> {
            Pin::new(&mut self.stream).poll_flush(context)
        }

        fn poll_shutdown(mut self: Pin<&mut Self>, context: &mut Context<'_>) -> Poll<std::io::Result<()>> {
            Pin::new(&mut self.stream).poll_shutdown(context)
        }
    }

    impl AbortableSink for RecordingSink {
        fn abort(self) {
            self.is_aborted.store(true, Ordering::SeqCst);
        }

        fn prepare_for_a_stranger(&mut self) {}

        fn is_everything_acknowledged(&self) -> std::io::Result<bool> {
            Ok(true)
        }
    }

    async fn end_of_a_writer(is_stalled: bool, mode: CloseMode) -> (WriterEnd, bool) {
        let (stream, _peer) = duplex(if is_stalled { 4 } else { 4_096 });
        let is_aborted = Arc::new(AtomicBool::new(false));
        let standing = SessionStanding::builder()
            .trust_view(FakeTrustView::arc())
            .remote_fingerprint(fingerprint_of_key_seed(1))
            .admitted_standing(PeerStanding::Unknown)
            .identity_generation(0)
            .revocation_count(0)
            .build();
        let close = CloseSignal::builder().standing(standing.clone()).build();
        let (commands, command_receiver) = mpsc::channel(4);
        let (_activity, activity_receiver) = watch::channel(SessionActivity::Idle);
        let (end, mut end_receiver) = watch::channel(None);
        let writer = SessionWriter::builder()
            .sink(RecordingSink {
                stream,
                is_aborted: Arc::clone(&is_aborted),
            })
            .cipher(finished_sessions().0.0)
            .commands(command_receiver)
            .close(close.clone())
            .binding(SessionBinding::new(None, None))
            .activity(activity_receiver)
            .end(end)
            .standing(standing)
            .build();
        commands.send(Record::Pong).await.unwrap();
        let running = tokio::spawn(writer.run());
        sleep(Duration::from_millis(1)).await;

        close.request(mode);
        timeout(Duration::from_secs(60), running).await.unwrap().unwrap();

        let ended = end_receiver.borrow_and_update().unwrap();
        (ended, is_aborted.load(Ordering::SeqCst))
    }

    #[tokio::test(start_paused = true)]
    async fn the_sink_is_reset_when_a_limit_passes_a_write_is_cut_or_an_abort_is_asked() {
        let stalled = Some(TransportFailure::WriteStall);
        let ended = None;
        for (is_stalled, mode, expected) in [
            (false, CloseMode::Graceful(None), ended),
            (false, CloseMode::PeerEnded, ended),
            (false, CloseMode::Abort, Some(WriterEnd::Reset(None))),
            (true, CloseMode::Abort, Some(WriterEnd::Reset(None))),
            (true, CloseMode::PeerEnded, Some(WriterEnd::Reset(None))),
            (true, CloseMode::Graceful(None), Some(WriterEnd::Reset(stalled))),
            (true, CloseMode::Revocation, Some(WriterEnd::Reset(stalled))),
        ] {
            let is_reset = expected.is_some();
            let deadline = Instant::now() + Duration::from_millis(1) + ProtocolTimeouts::PEER_END_AFTER_OWN_END;
            let end = expected.unwrap_or(WriterEnd::DirectionEnded(deadline));

            assert_eq!(end_of_a_writer(is_stalled, mode).await, (end, is_reset));
        }
    }
}
