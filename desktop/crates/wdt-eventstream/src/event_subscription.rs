use std::num::NonZeroUsize;
use std::sync::Arc;

use tokio::sync::broadcast::{self, error::RecvError};

use crate::EventStreamLagged;

pub(crate) struct EventSubscription<SpecificEvent> {
    receiver: broadcast::Receiver<Arc<SpecificEvent>>,
    capacity: NonZeroUsize,
}

type EventOutcome<SpecificEvent> = Result<Arc<SpecificEvent>, EventStreamLagged>;

impl<SpecificEvent> EventSubscription<SpecificEvent>
where
    SpecificEvent: Send + Sync,
{
    pub(crate) fn new(receiver: broadcast::Receiver<Arc<SpecificEvent>>, capacity: NonZeroUsize) -> Self {
        Self { receiver, capacity }
    }

    pub(crate) async fn next_outcome(mut self) -> Option<(EventOutcome<SpecificEvent>, Self)> {
        let mut skipped_event_count = 0;
        loop {
            let is_over_capacity = self.receiver.len() > self.capacity.get();
            if skipped_event_count > 0 && !is_over_capacity {
                return Some((Err(EventStreamLagged { skipped_event_count }), self));
            }
            match self.receiver.recv().await {
                Ok(_) if is_over_capacity => skipped_event_count += 1,
                Ok(event) => return Some((Ok(event), self)),
                Err(RecvError::Lagged(overwritten_event_count)) => skipped_event_count += overwritten_event_count,
                Err(RecvError::Closed) => return None,
            }
        }
    }
}
