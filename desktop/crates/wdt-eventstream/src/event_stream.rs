use std::any::{Any, TypeId};
use std::collections::HashMap;
use std::num::NonZeroUsize;
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};

use futures::{Stream, StreamExt, stream};
use tokio::sync::broadcast;

use crate::EventStreamLagged;
use crate::event_subscription::EventSubscription;

const DEFAULT_CAPACITY_PER_EVENT_TYPE: NonZeroUsize = NonZeroUsize::MIN.saturating_add(63);

type ErasedSender = Box<dyn Any + Send + Sync>;

#[derive(Clone, Debug)]
pub struct EventStream {
    capacity_per_event_type: NonZeroUsize,
    senders: Arc<Mutex<HashMap<TypeId, ErasedSender>>>,
}

impl EventStream {
    pub fn with_capacity_per_event_type(capacity_per_event_type: NonZeroUsize) -> Self {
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
        let subscription = EventSubscription::new(
            self.sender_for::<SpecificEvent>().subscribe(),
            self.capacity_per_event_type,
        );
        stream::unfold(subscription, EventSubscription::next_outcome)
            .fuse()
            .boxed()
    }

    fn sender_for<SpecificEvent>(&self) -> broadcast::Sender<Arc<SpecificEvent>>
    where
        SpecificEvent: Any + Send + Sync,
    {
        let mut senders = self.lock_senders();
        if let Some(sender) = existing_sender::<SpecificEvent>(&senders) {
            return sender;
        }
        let (sender, _) = broadcast::channel(self.capacity_per_event_type.get());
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
    use std::num::NonZeroUsize;
    use std::time::Duration;

    use futures::StreamExt;
    use tokio::time::timeout;

    use super::EventStream;
    use crate::EventStreamLagged;

    fn event_stream_of_capacity(capacity_per_event_type: usize) -> EventStream {
        EventStream::with_capacity_per_event_type(NonZeroUsize::new(capacity_per_event_type).unwrap())
    }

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
        let event_stream = event_stream_of_capacity(4);
        let mut progress_changes = Box::pin(event_stream.subscribe::<TransferProgressChanged>());

        for transferred_bytes in 0..6 {
            event_stream.publish(TransferProgressChanged { transferred_bytes });
        }

        let mut received = Vec::new();
        for _ in 0..5 {
            let outcome = timeout(Duration::from_secs(1), progress_changes.next()).await.unwrap();
            received.push(outcome.map(|outcome| outcome.map(|event| event.transferred_bytes)));
        }
        assert_eq!(
            received,
            vec![
                Some(Err(EventStreamLagged { skipped_event_count: 2 })),
                Some(Ok(2)),
                Some(Ok(3)),
                Some(Ok(4)),
                Some(Ok(5)),
            ]
        );
    }

    #[tokio::test]
    async fn a_capacity_that_is_not_a_power_of_two_is_the_exact_buffer_size() {
        for capacity in [1_u32, 3, 5] {
            let event_stream = event_stream_of_capacity(capacity as usize);
            let mut progress_changes = Box::pin(event_stream.subscribe::<TransferProgressChanged>());
            for transferred_bytes in 0..capacity + 2 {
                event_stream.publish(TransferProgressChanged { transferred_bytes });
            }

            let mut received = Vec::new();
            for _ in 0..=capacity {
                let outcome = timeout(Duration::from_secs(1), progress_changes.next()).await.unwrap();
                received.push(outcome.map(|outcome| outcome.map(|event| event.transferred_bytes)));
            }

            let expected: Vec<_> = std::iter::once(Some(Err(EventStreamLagged { skipped_event_count: 2 })))
                .chain((2..capacity + 2).map(|transferred_bytes| Some(Ok(transferred_bytes))))
                .collect();
            assert_eq!(received, expected, "capacity {capacity}");
        }
    }

    #[tokio::test]
    async fn the_stream_delivers_what_is_buffered_and_ends_when_every_publisher_is_gone() {
        let event_stream = event_stream_of_capacity(3);
        let progress_changes = event_stream.subscribe::<TransferProgressChanged>();
        for transferred_bytes in 0..4 {
            event_stream.publish(TransferProgressChanged { transferred_bytes });
        }
        drop(event_stream);

        let received = timeout(
            Duration::from_secs(1),
            progress_changes
                .map(|outcome| outcome.map(|event| event.transferred_bytes))
                .collect::<Vec<_>>(),
        )
        .await
        .unwrap();

        assert_eq!(
            received,
            vec![Err(EventStreamLagged { skipped_event_count: 1 }), Ok(1), Ok(2), Ok(3),]
        );
    }

    #[tokio::test]
    async fn an_ended_stream_keeps_returning_none_when_polled_again() {
        let event_stream = EventStream::default();
        let mut transfer_events = event_stream.subscribe::<TransferStarted>();
        drop(event_stream);

        for _ in 0..3 {
            let received = timeout(Duration::from_secs(1), transfer_events.next()).await.unwrap();
            assert!(received.is_none());
        }
    }

    #[tokio::test]
    async fn lag_does_not_end_the_stream() {
        let event_stream = event_stream_of_capacity(4);
        let mut progress_changes = Box::pin(event_stream.subscribe::<TransferProgressChanged>());
        for transferred_bytes in 0..6 {
            event_stream.publish(TransferProgressChanged { transferred_bytes });
        }
        for _ in 0..5 {
            timeout(Duration::from_secs(1), progress_changes.next()).await.unwrap();
        }

        event_stream.publish(TransferProgressChanged { transferred_bytes: 6 });

        let received = timeout(Duration::from_secs(1), progress_changes.next()).await.unwrap();
        assert_eq!(
            received.map(|outcome| outcome.map(|event| event.transferred_bytes)),
            Some(Ok(6))
        );
    }

    #[tokio::test]
    async fn the_default_capacity_buffers_sixty_four_events_per_type() {
        let event_stream = EventStream::default();
        let mut early_progress_changes = Box::pin(event_stream.subscribe::<TransferProgressChanged>());
        event_stream.publish(TransferProgressChanged { transferred_bytes: 0 });
        let mut late_progress_changes = Box::pin(event_stream.subscribe::<TransferProgressChanged>());

        for transferred_bytes in 1..=64 {
            event_stream.publish(TransferProgressChanged { transferred_bytes });
        }

        let early_first = timeout(Duration::from_secs(1), early_progress_changes.next())
            .await
            .unwrap();
        let early_second = timeout(Duration::from_secs(1), early_progress_changes.next())
            .await
            .unwrap();
        let late_first = timeout(Duration::from_secs(1), late_progress_changes.next())
            .await
            .unwrap();
        assert_eq!(early_first, Some(Err(EventStreamLagged { skipped_event_count: 1 })));
        assert_eq!(
            early_second.map(|outcome| outcome.map(|event| event.transferred_bytes)),
            Some(Ok(1))
        );
        assert_eq!(
            late_first.map(|outcome| outcome.map(|event| event.transferred_bytes)),
            Some(Ok(1))
        );
    }

    #[test]
    fn publish_counts_the_subscribers_registered_when_subscribe_returns() {
        let event_stream = EventStream::default();
        let first_subscription = event_stream.subscribe::<PeerAppeared>();
        let _second_subscription = event_stream.subscribe::<PeerAppeared>();

        let count_with_both = event_stream.publish(PeerAppeared { peer_name: "tablet" });
        drop(first_subscription);
        let count_after_one_left = event_stream.publish(PeerAppeared { peer_name: "tablet" });

        assert_eq!((count_with_both, count_after_one_left), (2, 1));
    }

    #[test]
    fn publish_reports_zero_once_every_subscriber_has_left() {
        let event_stream = EventStream::default();
        drop(event_stream.subscribe::<PeerAppeared>());

        let receiver_count = event_stream.publish(PeerAppeared { peer_name: "phone" });

        assert_eq!(receiver_count, 0);
    }

    #[tokio::test]
    async fn a_subscriber_receives_only_events_published_after_subscribing() {
        let event_stream = EventStream::default();
        let _earlier_subscription = event_stream.subscribe::<TransferStarted>();
        event_stream.publish(TransferStarted { transfer_identifier: 1 });
        let mut transfer_events = Box::pin(event_stream.subscribe::<TransferStarted>());

        event_stream.publish(TransferStarted { transfer_identifier: 2 });

        let received = timeout(Duration::from_secs(1), transfer_events.next()).await.unwrap();
        assert_eq!(
            received.map(|outcome| outcome.map(|event| event.transfer_identifier)),
            Some(Ok(2))
        );
    }

    #[tokio::test]
    async fn a_clone_publishes_to_subscribers_of_the_original() {
        let event_stream = EventStream::default();
        let mut transfer_events = Box::pin(event_stream.subscribe::<TransferStarted>());

        let receiver_count = event_stream.clone().publish(TransferStarted { transfer_identifier: 3 });

        let received = timeout(Duration::from_secs(1), transfer_events.next()).await.unwrap();
        assert_eq!(receiver_count, 1);
        assert_eq!(
            received.map(|outcome| outcome.map(|event| event.transfer_identifier)),
            Some(Ok(3))
        );
    }

    #[tokio::test]
    async fn a_burst_of_one_event_type_does_not_evict_another_type() {
        let event_stream = event_stream_of_capacity(4);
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
