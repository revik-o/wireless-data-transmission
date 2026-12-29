use std::sync::Arc;

use tokio::io::AsyncWriteExt;
use tokio::sync::mpsc;
use wdt_protocol::DeviceHello;

use crate::{
    AbortableSink, AbortableSource, ClosingStranger, FrameReader, GracefulClose, PendingHandshakePermit,
    ResponderHandshake, SessionClosedTrace, SessionConnection, SessionContext, SessionError, SessionPhase,
};

#[derive(bon::Builder)]
pub(crate) struct IncomingConnection<Source, Sink> {
    context: SessionContext,
    local_device_hello: DeviceHello,
    frames: FrameReader<Source>,
    sink: Sink,
    permit: PendingHandshakePermit,
    established: mpsc::Sender<SessionConnection>,
}

impl<Source: AbortableSource, Sink: AbortableSink> IncomingConnection<Source, Sink> {
    pub(crate) async fn serve(mut self) {
        let phase_tracker = Arc::new(self.context.new_phase_tracker());
        phase_tracker.advance_to(SessionPhase::Handshaking);
        let stranger = ClosingStranger::builder()
            .limits(Arc::clone(self.context.connection_limits()))
            .build();
        let handshake = ResponderHandshake::builder()
            .local_device_hello(self.local_device_hello.clone())
            .trust_view(Arc::clone(self.context.trust_view()))
            .connection_limits(Arc::clone(self.context.connection_limits()))
            .closing_stranger(stranger.clone())
            .handshake_timeouts(self.context.handshake_timeouts())
            .build();
        match handshake.run(&mut self.frames, &mut self.sink).await {
            Ok(handshake) => {
                let connection =
                    SessionConnection::start(handshake, self.frames, self.sink, &self.context, phase_tracker);
                let _ = self.established.send(connection).await;
                drop(self.permit);
            }
            Err(error) => {
                self.context
                    .event_stream()
                    .publish(SessionClosedTrace::of_failed_connection(&error, None));
                phase_tracker.advance_to(SessionPhase::Closed);
                Self::close_failed(&error, &stranger, self.frames, self.sink).await;
                drop(self.permit);
            }
        }
    }

    async fn close_failed(
        error: &SessionError,
        stranger: &ClosingStranger,
        mut frames: FrameReader<Source>,
        mut sink: Sink,
    ) {
        if !error.is_closed_gracefully() {
            sink.abort();
            return;
        }
        if stranger.has_begun() {
            sink.prepare_for_a_stranger();
            frames.source_mut().reset_when_closed();
            let closing = GracefulClose::close_a_stranger(frames.source_mut(), &mut sink);
            let _ = ClosingStranger::unless_evicted(Some(stranger), closing).await;
            sink.abort();
            return;
        }
        let closing = async {
            let _ = sink.shutdown().await;
            GracefulClose::drain_until_peer_closes(frames.source_mut()).await;
        };
        closing.await;
    }
}
