use futures::Stream;
use tokio::sync::watch;
use tokio_stream::wrappers::WatchStream;

#[derive(Debug)]
pub struct ObservableState<Value> {
    sender: watch::Sender<Value>,
}

impl<Value> ObservableState<Value>
where
    Value: Clone + Send + Sync + 'static,
{
    pub fn new(initial_value: Value) -> Self {
        let (sender, _) = watch::channel(initial_value);
        Self { sender }
    }

    pub fn current(&self) -> Value {
        self.sender.borrow().clone()
    }

    pub fn replace(&self, value: Value) {
        self.sender.send_replace(value);
    }

    pub fn subscribe(&self) -> impl Stream<Item = Value> + Send + use<Value> {
        WatchStream::new(self.sender.subscribe())
    }
}

#[cfg(test)]
mod tests {
    use std::time::Duration;

    use futures::StreamExt;
    use tokio::time::timeout;

    use super::ObservableState;

    #[tokio::test]
    async fn subscribe_starts_with_the_current_value_and_follows_replacements() {
        let observable_state = ObservableState::new(1_u32);
        let mut values = Box::pin(observable_state.subscribe());

        let first = timeout(Duration::from_secs(1), values.next()).await.unwrap();
        observable_state.replace(2);
        let second = timeout(Duration::from_secs(1), values.next()).await.unwrap();

        assert_eq!((first, second), (Some(1), Some(2)));
        assert_eq!(observable_state.current(), 2);
    }

    #[tokio::test]
    async fn an_ended_stream_keeps_returning_none_when_polled_again() {
        let observable_state = ObservableState::new(1_u32);
        let mut values = Box::pin(observable_state.subscribe());
        observable_state.replace(2);
        drop(observable_state);

        let mut received = Vec::new();
        for _ in 0..4 {
            received.push(timeout(Duration::from_secs(1), values.next()).await.unwrap());
        }

        assert_eq!(received, vec![Some(2), None, None, None]);
    }

    #[tokio::test]
    async fn a_slow_subscriber_skips_to_the_latest_value_without_a_lag_notice() {
        let observable_state = ObservableState::new(0_u32);
        let mut values = Box::pin(observable_state.subscribe());
        timeout(Duration::from_secs(1), values.next()).await.unwrap();

        for value in 1..=100 {
            observable_state.replace(value);
        }

        let latest = timeout(Duration::from_secs(1), values.next()).await.unwrap();
        assert_eq!(latest, Some(100));
    }
}
