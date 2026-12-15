use futures::Stream;
use wdt_eventstream::ObservableState;
use wdt_ipc_contract::BackendReadiness;

#[derive(Debug)]
pub struct BackendReadinessState {
    readiness: ObservableState<BackendReadiness>,
}

impl BackendReadinessState {
    pub fn starting() -> Self {
        Self {
            readiness: ObservableState::new(BackendReadiness::Starting),
        }
    }

    pub fn current(&self) -> BackendReadiness {
        self.readiness.current()
    }

    pub fn subscribe(&self) -> impl Stream<Item = BackendReadiness> + Send + use<> {
        self.readiness.subscribe()
    }

    pub fn become_ready(&self) {
        self.readiness.replace(BackendReadiness::Ready);
    }

    pub fn become_failed(&self, error_code: String) {
        self.readiness.replace(BackendReadiness::Failed { error_code });
    }
}

#[cfg(test)]
mod tests {
    use std::time::Duration;

    use futures::StreamExt;
    use tokio::time::timeout;
    use wdt_ipc_contract::BackendReadiness;

    use super::BackendReadinessState;

    #[test]
    fn a_new_state_is_starting() {
        assert_eq!(BackendReadinessState::starting().current(), BackendReadiness::Starting);
    }

    #[tokio::test]
    async fn subscribers_see_starting_then_ready() {
        let state = BackendReadinessState::starting();
        let mut readiness_changes = Box::pin(state.subscribe());

        let first = timeout(Duration::from_secs(1), readiness_changes.next()).await.unwrap();
        state.become_ready();
        let second = timeout(Duration::from_secs(1), readiness_changes.next()).await.unwrap();

        assert_eq!(first, Some(BackendReadiness::Starting));
        assert_eq!(second, Some(BackendReadiness::Ready));
    }

    #[test]
    fn failure_carries_the_stable_error_code() {
        let state = BackendReadinessState::starting();

        state.become_failed("nodeStartFailed".to_owned());

        assert_eq!(
            state.current(),
            BackendReadiness::Failed {
                error_code: "nodeStartFailed".to_owned()
            }
        );
    }
}
