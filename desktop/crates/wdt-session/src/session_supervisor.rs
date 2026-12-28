use std::sync::Arc;

use tokio::sync::oneshot;

use crate::{
    AbortableSink, AbortableSource, CloseMode, CloseSignal, SessionBinding, SessionEndReason, SessionPhase,
    SessionPhaseTracker, SessionReader, SessionWriter,
};

#[derive(bon::Builder)]
pub(crate) struct SessionSupervisor<Source, Sink> {
    reader: SessionReader<Source>,
    writer: SessionWriter<Sink>,
    end: oneshot::Sender<SessionEndReason>,
    close: CloseSignal,
    binding: SessionBinding,
    phase_tracker: Arc<SessionPhaseTracker>,
}

impl<Source: AbortableSource, Sink: AbortableSink> SessionSupervisor<Source, Sink> {
    pub(crate) fn start(self) {
        self.phase_tracker.advance_to(SessionPhase::Established);
        let reading = tokio::spawn(self.reader.run(self.end));
        let writing = tokio::spawn(self.writer.run());
        tokio::spawn(async move {
            if reading.await.is_err() {
                self.binding.release_registration();
                self.close.request(CloseMode::Abort);
            }
            self.phase_tracker.advance_to(SessionPhase::Closed);
            let _ = writing.await;
            self.close.end_closing();
        });
    }
}
