#[derive(Clone, Copy, Debug, PartialEq, Eq, thiserror::Error)]
#[error("the subscriber fell behind and missed {skipped_event_count} events")]
pub struct EventStreamLagged {
    pub skipped_event_count: u64,
}
