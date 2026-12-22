use std::sync::Arc;

use tokio::io::AsyncRead;
use tokio::sync::{mpsc, watch};
use tokio_stream::wrappers::ReceiverStream;
use wdt_crypto::{DeviceFingerprint, NoiseRole, SasCode};
use wdt_protocol::{ControlMessage, DeviceHello, Record};

use crate::session_writer::PriorityClose;
use crate::{
    AbortableSink, ConnectionIntent, ConnectionLimits, EstablishedHandshake, FrameReader, LocalTrustView, RecordCodec,
    SessionActivity, SessionError, SessionGuard, SessionInbound, SessionReader, SessionWriter, WriterCommand,
};

const QUEUE_CAPACITY: usize = 64;

pub struct SessionConnection {
    pub role: NoiseRole,
    pub remote_fingerprint: DeviceFingerprint,
    pub remote_device_hello: DeviceHello,
    pub connection_intent: ConnectionIntent,
    pub sas_code: SasCode,
    commands: mpsc::Sender<WriterCommand>,
    priority_close: mpsc::Sender<PriorityClose>,
    activity: watch::Sender<SessionActivity>,
    inbound: Option<mpsc::Receiver<SessionInbound>>,
}

impl SessionConnection {
    pub(crate) fn start<Source, Sink>(
        established: EstablishedHandshake,
        frames: FrameReader<Source>,
        sink: Sink,
        trust_view: &Arc<dyn LocalTrustView>,
        connection_limits: &Arc<ConnectionLimits>,
    ) -> Self
    where
        Source: AsyncRead + Unpin + Send + 'static,
        Sink: AbortableSink,
    {
        let EstablishedHandshake {
            role,
            remote_fingerprint,
            remote_device_hello,
            connection_intent,
            sas_code,
            send_cipher,
            receive_cipher,
            scope,
            admitted_standing,
            unknown_session_permit,
            ..
        } = established;
        let (command_sender, command_receiver) = mpsc::channel(QUEUE_CAPACITY);
        let (inbound_sender, inbound_receiver) = mpsc::channel(QUEUE_CAPACITY);
        let (activity_sender, activity_receiver) = watch::channel(SessionActivity::Idle);
        let (priority_sender, priority_receiver) = mpsc::channel(1);
        let (failure_sender, failure_receiver) = watch::channel(None);
        let guard = SessionGuard::builder()
            .remote_fingerprint(remote_fingerprint)
            .connection_intent(connection_intent.clone())
            .scope(scope)
            .admitted_standing(admitted_standing)
            .trust_view(Arc::clone(trust_view))
            .connection_limits(Arc::clone(connection_limits))
            .build();
        let reader = SessionReader::builder()
            .frames(frames)
            .cipher(receive_cipher)
            .guard(guard)
            .remote_fingerprint(remote_fingerprint)
            .purpose(connection_intent.connection_purpose)
            .inbound(inbound_sender)
            .writer(command_sender.clone())
            .priority_close(priority_sender.clone())
            .activity(activity_receiver.clone())
            .writer_failure(failure_receiver)
            .revocations(trust_view.subscribe_revocations())
            .build();
        let writer = SessionWriter::builder()
            .sink(sink)
            .cipher(send_cipher)
            .commands(command_receiver)
            .priority_close(priority_receiver)
            .activity(activity_receiver)
            .failure(failure_sender)
            .build();
        tokio::spawn(async move {
            reader.run().await;
            drop(unknown_session_permit);
        });
        tokio::spawn(writer.run());
        Self {
            role,
            remote_fingerprint,
            remote_device_hello,
            connection_intent,
            sas_code,
            commands: command_sender,
            priority_close: priority_sender,
            activity: activity_sender,
            inbound: Some(inbound_receiver),
        }
    }

    pub fn subscribe(&mut self) -> Option<ReceiverStream<SessionInbound>> {
        self.inbound.take().map(ReceiverStream::new)
    }

    pub async fn send_record(&self, record: Record) -> Result<(), SessionError> {
        self.commands
            .send(WriterCommand::Send(record))
            .await
            .map_err(|_| SessionError::SessionClosed)
    }

    pub async fn send_message(&self, message: &ControlMessage) -> Result<(), SessionError> {
        self.send_record(RecordCodec::control_record(message)?).await
    }

    pub fn set_activity(&self, activity: SessionActivity) {
        self.activity.send_replace(activity);
    }

    pub fn close(&self) {
        let _ = self.priority_close.try_send(PriorityClose::Finish);
    }
}
