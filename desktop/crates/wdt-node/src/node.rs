use wdt_clipboard::ClipboardAccess;
use wdt_eventstream::EventStream;
use wdt_session::SessionPhaseTracker;
use wdt_storage::Database;

#[derive(bon::Builder)]
pub struct Node {
    #[builder(default)]
    event_stream: EventStream,
    database: Database,
    clipboard: Box<dyn ClipboardAccess>,
}

impl Node {
    pub fn event_stream(&self) -> &EventStream {
        &self.event_stream
    }

    pub fn database(&self) -> &Database {
        &self.database
    }

    pub fn clipboard(&self) -> &dyn ClipboardAccess {
        self.clipboard.as_ref()
    }

    pub fn new_session_phase_tracker(&self) -> SessionPhaseTracker {
        SessionPhaseTracker::new(self.event_stream.clone())
    }
}

#[cfg(test)]
mod tests {
    use std::time::Duration;

    use futures::StreamExt;
    use tokio::time::timeout;
    use wdt_clipboard::InMemoryClipboard;
    use wdt_session::{SessionPhase, SessionPhaseChanged};
    use wdt_storage::Database;

    use super::Node;

    #[tokio::test]
    async fn node_wires_session_events_to_its_event_stream() {
        let node = Node::builder()
            .database(Database::open_in_memory().unwrap())
            .clipboard(Box::new(InMemoryClipboard::default()))
            .build();
        let mut phase_changes = Box::pin(node.event_stream().subscribe::<SessionPhaseChanged>());

        node.new_session_phase_tracker().advance_to(SessionPhase::Established);

        let received = timeout(Duration::from_secs(1), phase_changes.next()).await.unwrap();
        assert_eq!(
            received.and_then(Result::ok).map(|phase_changed| phase_changed.phase),
            Some(SessionPhase::Established)
        );
    }

    #[test]
    fn node_exposes_its_storage_and_clipboard() {
        let node = Node::builder()
            .database(Database::open_in_memory().unwrap())
            .clipboard(Box::new(InMemoryClipboard::default()))
            .build();

        assert!(node.database().sqlite_version().unwrap().starts_with("3."));
        assert_eq!(node.clipboard().read_text().unwrap(), None);
    }
}
