use tokio::io::AsyncWriteExt;
use tokio::sync::{mpsc, watch};
use tokio::time::{Instant, sleep_until};
use wdt_crypto::TransportCipher;
use wdt_protocol::Record;

use crate::{AbortableSink, FrameWriter, RecordCodec, SessionActivity, SessionError, TransportFailure};

pub(crate) enum WriterCommand {
    Send(Record),
    Finish,
}

pub(crate) enum PriorityClose {
    Abort,
    Finish,
    Refuse(Record),
}

#[derive(bon::Builder)]
pub(crate) struct SessionWriter<Sink> {
    sink: Sink,
    cipher: TransportCipher,
    commands: mpsc::Receiver<WriterCommand>,
    priority_close: mpsc::Receiver<PriorityClose>,
    activity: watch::Receiver<SessionActivity>,
    failure: watch::Sender<Option<TransportFailure>>,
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
                Some(close) = self.priority_close.recv() => return self.close_with(close).await,
                command = self.commands.recv() => match command {
                    Some(WriterCommand::Send(record)) => {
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
            PriorityClose::Finish => self.finish(None).await,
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
        FrameWriter::write_frame(&mut self.sink, &frame).await
    }
}
