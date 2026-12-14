use wdt_eventstream::{EventStream, ObservableState};

use crate::{SessionPhase, SessionPhaseChanged};

#[derive(Debug)]
pub struct SessionPhaseTracker {
    event_stream: EventStream,
    phase: ObservableState<SessionPhase>,
}

impl SessionPhaseTracker {
    pub fn new(event_stream: EventStream) -> Self {
        Self {
            event_stream,
            phase: ObservableState::new(SessionPhase::Connecting),
        }
    }

    pub fn current_phase(&self) -> SessionPhase {
        self.phase.current()
    }

    pub fn advance_to(&self, phase: SessionPhase) {
        self.phase.replace(phase);
        self.event_stream.publish(SessionPhaseChanged { phase });
    }
}

#[cfg(test)]
mod tests {
    use std::time::Duration;

    use futures::StreamExt;
    use tokio::time::timeout;
    use wdt_eventstream::EventStream;

    use super::SessionPhaseTracker;
    use crate::{SessionPhase, SessionPhaseChanged};

    #[tokio::test]
    async fn advancing_publishes_a_phase_changed_event_and_updates_the_current_phase() {
        let event_stream = EventStream::default();
        let tracker = SessionPhaseTracker::new(event_stream.clone());
        let mut phase_changes = Box::pin(event_stream.subscribe::<SessionPhaseChanged>());

        tracker.advance_to(SessionPhase::Handshaking);

        let received = timeout(Duration::from_secs(1), phase_changes.next()).await.unwrap();
        assert_eq!(
            received.and_then(Result::ok).as_deref(),
            Some(&SessionPhaseChanged {
                phase: SessionPhase::Handshaking
            })
        );
        assert_eq!(tracker.current_phase(), SessionPhase::Handshaking);
    }
}
