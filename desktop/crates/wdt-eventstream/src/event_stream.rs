use std::any::{Any, TypeId};
use std::collections::HashMap;
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};

use futures::{Stream, StreamExt};
use tokio::sync::broadcast;
use tokio_stream::wrappers::{BroadcastStream, errors::BroadcastStreamRecvError};

use crate::EventStreamLagged;

const DEFAULT_CAPACITY_PER_EVENT_TYPE: usize = 64;

type ErasedSender = Box<dyn Any + Send + Sync>;

#[derive(Clone, Debug)]
pub struct EventStream {
    capacity_per_event_type: usize,
    senders: Arc<Mutex<HashMap<TypeId, ErasedSender>>>,
}

impl EventStream {
    pub fn with_capacity_per_event_type(capacity_per_event_type: usize) -> Self {
        Self {
            capacity_per_event_type,
            senders: Arc::default(),
        }
    }

    pub fn publish<SpecificEvent>(&self, event: SpecificEvent) -> usize
    where
        SpecificEvent: Any + Send + Sync,
    {
        let sender = existing_sender::<SpecificEvent>(&self.lock_senders());
        sender.map_or(0, |sender| sender.send(Arc::new(event)).unwrap_or(0))
    }

    pub fn subscribe<SpecificEvent>(
        &self,
    ) -> impl Stream<Item = Result<Arc<SpecificEvent>, EventStreamLagged>> + Send + use<SpecificEvent>
    where
        SpecificEvent: Any + Send + Sync,
    {
        BroadcastStream::new(self.sender_for::<SpecificEvent>().subscribe()).map(|received| match received {
            Ok(event) => Ok(event),
            Err(BroadcastStreamRecvError::Lagged(skipped_event_count)) => {
                Err(EventStreamLagged { skipped_event_count })
            }
        })
    }

    fn sender_for<SpecificEvent>(&self) -> broadcast::Sender<Arc<SpecificEvent>>
    where
        SpecificEvent: Any + Send + Sync,
    {
        let mut senders = self.lock_senders();
        if let Some(sender) = existing_sender::<SpecificEvent>(&senders) {
            return sender;
        }
        let (sender, _) = broadcast::channel(self.capacity_per_event_type);
        senders.insert(TypeId::of::<SpecificEvent>(), Box::new(sender.clone()));
        sender
    }

    fn lock_senders(&self) -> MutexGuard<'_, HashMap<TypeId, ErasedSender>> {
        self.senders.lock().unwrap_or_else(PoisonError::into_inner)
    }
}

fn existing_sender<SpecificEvent>(
    senders: &HashMap<TypeId, ErasedSender>,
) -> Option<broadcast::Sender<Arc<SpecificEvent>>>
where
    SpecificEvent: Any + Send + Sync,
{
    senders
        .get(&TypeId::of::<SpecificEvent>())
        .and_then(|erased_sender| erased_sender.downcast_ref::<broadcast::Sender<Arc<SpecificEvent>>>())
        .cloned()
}

impl Default for EventStream {
    fn default() -> Self {
        Self::with_capacity_per_event_type(DEFAULT_CAPACITY_PER_EVENT_TYPE)
    }
}

#[cfg(test)]
mod tests {
    use std::future::ready;
    use std::time::Duration;

    use futures::StreamExt;
    use tokio::time::timeout;

    use super::EventStream;
    use crate::EventStreamLagged;

    #[derive(Debug, PartialEq)]
    struct TransferStarted {
        transfer_identifier: u32,
    }

    #[derive(Debug, PartialEq)]
    struct TransferCompleted {
        transfer_identifier: u32,
    }

    #[derive(Debug, PartialEq)]
    struct TransferProgressChanged {
        transferred_bytes: u32,
    }

    #[derive(Debug, PartialEq)]
    struct PeerAppeared {
        peer_name: &'static str,
    }

    #[tokio::test]
    async fn subscribe_delivers_only_events_of_the_requested_type() {
        let event_stream = EventStream::default();
        let mut transfer_events = Box::pin(event_stream.subscribe::<TransferStarted>());
        let _peer_events = event_stream.subscribe::<PeerAppeared>();

        event_stream.publish(PeerAppeared { peer_name: "laptop" });
        event_stream.publish(TransferStarted { transfer_identifier: 7 });

        let received = timeout(Duration::from_secs(1), transfer_events.next()).await.unwrap();
        assert_eq!(
            received.map(|outcome| outcome.map(|event| event.transfer_identifier)),
            Some(Ok(7))
        );
    }

    #[tokio::test]
    async fn operators_chain_on_the_subscribed_stream() {
        let event_stream = EventStream::default();
        let mut even_transfers = Box::pin(
            event_stream
                .subscribe::<TransferStarted>()
                .filter_map(|outcome| ready(outcome.ok()))
                .filter(|transfer_started| ready(transfer_started.transfer_identifier % 2 == 0))
                .map(|transfer_started| transfer_started.transfer_identifier),
        );

        event_stream.publish(TransferStarted { transfer_identifier: 1 });
        event_stream.publish(TransferStarted { transfer_identifier: 2 });

        let received = timeout(Duration::from_secs(1), even_transfers.next()).await.unwrap();
        assert_eq!(received, Some(2));
    }

    #[test]
    fn publish_without_subscribers_reports_zero_receivers() {
        let event_stream = EventStream::default();

        let receiver_count = event_stream.publish(PeerAppeared { peer_name: "phone" });

        assert_eq!(receiver_count, 0);
    }

    #[tokio::test]
    async fn slow_subscriber_learns_the_count_of_missed_events() {
        let event_stream = EventStream::with_capacity_per_event_type(4);
        let mut progress_changes = Box::pin(event_stream.subscribe::<TransferProgressChanged>());

        for transferred_bytes in 0..6 {
            event_stream.publish(TransferProgressChanged { transferred_bytes });
        }

        let first = timeout(Duration::from_secs(1), progress_changes.next()).await.unwrap();
        let second = timeout(Duration::from_secs(1), progress_changes.next()).await.unwrap();
        assert_eq!(first, Some(Err(EventStreamLagged { skipped_event_count: 2 })));
        assert_eq!(
            second.map(|outcome| outcome.map(|event| event.transferred_bytes)),
            Some(Ok(2))
        );
    }

    #[tokio::test]
    async fn a_burst_of_one_event_type_does_not_evict_another_type() {
        let event_stream = EventStream::with_capacity_per_event_type(4);
        let mut completions = Box::pin(event_stream.subscribe::<TransferCompleted>());
        let _progress_changes = event_stream.subscribe::<TransferProgressChanged>();

        event_stream.publish(TransferCompleted { transfer_identifier: 5 });
        for transferred_bytes in 0..64 {
            event_stream.publish(TransferProgressChanged { transferred_bytes });
        }

        let received = timeout(Duration::from_secs(1), completions.next()).await.unwrap();
        assert_eq!(
            received.map(|outcome| outcome.map(|event| event.transfer_identifier)),
            Some(Ok(5))
        );
    }
}
