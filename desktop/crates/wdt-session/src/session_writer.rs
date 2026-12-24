use std::future::Future;
use std::time::Duration;

use tokio::io::AsyncWriteExt;
use tokio::sync::{mpsc, watch};
use tokio::time::{Instant, sleep_until};
use wdt_crypto::TransportCipher;
use wdt_protocol::{ErrorCode, Record};

use crate::{
    AbortableSink, FrameWriter, RecordCodec, SessionActivity, SessionError, SessionStanding, TransportFailure,
};

const WRITING_AFTER_CLOSE_REQUEST: Duration = Duration::from_secs(5);

pub(crate) enum WriterCommand {
    Send(Record),
    Finish,
}

#[derive(Clone)]
pub(crate) enum PriorityClose {
    AfterQueued,
    Abort,
    Finish,
    Refuse(Record),
}

impl PriorityClose {
    fn rank(&self) -> u8 {
        match self {
            Self::AfterQueued => 0,
            Self::Finish => 1,
            Self::Abort => 2,
            Self::Refuse(_) => 3,
        }
    }

    pub(crate) fn request(self, signal: &watch::Sender<Option<Self>>) {
        signal.send_if_modified(|current| {
            let is_stronger = current.as_ref().is_none_or(|current| self.rank() > current.rank());
            if is_stronger {
                *current = Some(self);
            }
            is_stronger
        });
    }
}

#[derive(bon::Builder)]
pub(crate) struct SessionWriter<Sink> {
    sink: Sink,
    cipher: TransportCipher,
    commands: mpsc::Receiver<WriterCommand>,
    priority_close: watch::Receiver<Option<PriorityClose>>,
    activity: watch::Receiver<SessionActivity>,
    failure: watch::Sender<Option<TransportFailure>>,
    standing: SessionStanding,
    #[builder(skip)]
    closing_deadline: Option<Instant>,
}

impl<Sink: AbortableSink> SessionWriter<Sink> {
    pub(crate) async fn run(mut self) {
        if let Err(error) = self.write_until_finished().await {
            self.failure.send_replace(Some(error.transport_failure()));
            self.sink.abort();
        }
    }

    async fn write_until_finished(&mut self) -> Result<(), SessionError> {
        let mut last_sent_at = Instant::now();
        loop {
            let ping_deadline = last_sent_at + self.activity.borrow().ping_interval();
            tokio::select! {
                biased;
                Ok(()) = self.priority_close.changed() => {
                    self.closing_deadline.get_or_insert_with(|| Instant::now() + WRITING_AFTER_CLOSE_REQUEST);
                    let requested = self.priority_close.borrow_and_update().clone();
                    match requested {
                        Some(PriorityClose::AfterQueued) | None => {}
                        Some(close) => return self.close_with(close).await,
                    }
                }
                command = self.commands.recv() => match command {
                    Some(WriterCommand::Send(record)) => {
                        if self.standing.is_lost() {
                            return self.close_with(PriorityClose::Refuse(RecordCodec::error_record(ErrorCode::UntrustedPeer)?)).await;
                        }
                        self.write(&record).await?;
                        last_sent_at = Instant::now();
                    }
                    Some(WriterCommand::Finish) | None => return self.finish(None).await,
                },
                () = sleep_until(ping_deadline) => {
                    self.write(&Record::Ping).await?;
                    last_sent_at = Instant::now();
                }
                changed = self.activity.changed() => {
                    if changed.is_err() {
                        return self.finish(None).await;
                    }
                }
            }
        }
    }

    async fn close_with(&mut self, close: PriorityClose) -> Result<(), SessionError> {
        match close {
            PriorityClose::Abort => Err(SessionError::ProtocolViolation),
            PriorityClose::AfterQueued | PriorityClose::Finish => self.finish(None).await,
            PriorityClose::Refuse(record) => self.finish(Some(record)).await,
        }
    }

    async fn finish(&mut self, final_record: Option<Record>) -> Result<(), SessionError> {
        if let Some(record) = final_record {
            self.write(&record).await?;
        }
        self.sink.shutdown().await?;
        Ok(())
    }

    async fn write(&mut self, record: &Record) -> Result<(), SessionError> {
        let frame = RecordCodec::seal(&mut self.cipher, record)?;
        let written = FrameWriter::write_frame(&mut self.sink, &frame);
        Self::before_closing_deadline(self.priority_close.clone(), &mut self.closing_deadline, written).await
    }

    async fn before_closing_deadline(
        mut close_requests: watch::Receiver<Option<PriorityClose>>,
        closing_deadline: &mut Option<Instant>,
        writing: impl Future<Output = Result<(), SessionError>>,
    ) -> Result<(), SessionError> {
        let deadline_passed = async {
            if closing_deadline.is_none() && close_requests.wait_for(Option::is_some).await.is_err() {
                std::future::pending::<()>().await;
            }
            sleep_until(*closing_deadline.get_or_insert_with(|| Instant::now() + WRITING_AFTER_CLOSE_REQUEST)).await;
        };
        tokio::select! {
            biased;
            written = writing => written,
            () = deadline_passed => Err(SessionError::WriteStall),
        }
    }
}

#[cfg(test)]
mod tests {
    use tokio::sync::watch;
    use wdt_protocol::Record;

    use super::PriorityClose;

    #[test]
    fn a_refusal_replaces_a_pending_finish_and_a_later_finish_or_abort_never_replaces_the_refusal() {
        let (signal, receiver) = watch::channel(None);

        PriorityClose::Finish.request(&signal);
        PriorityClose::Refuse(Record::Pong).request(&signal);
        PriorityClose::Finish.request(&signal);
        PriorityClose::Abort.request(&signal);

        assert!(matches!(*receiver.borrow(), Some(PriorityClose::Refuse(_))));
    }
}
