use std::sync::Arc;

use crate::{BackendReadinessState, NodeStartBehavior, StandInNode, StartupMark, StartupMarks};

pub struct NodeStartup {
    readiness: Arc<BackendReadinessState>,
    startup_marks: Arc<StartupMarks>,
}

impl NodeStartup {
    pub fn new(readiness: Arc<BackendReadinessState>, startup_marks: Arc<StartupMarks>) -> Self {
        Self {
            readiness,
            startup_marks,
        }
    }

    pub async fn run(&self, behavior: &NodeStartBehavior) {
        match StandInNode::start(behavior).await {
            Ok(_node) => {
                self.readiness.become_ready();
                self.startup_marks.record(StartupMark::NodeReady);
            }
            Err(failure) => {
                tracing::error!(%failure, "the node failed to start");
                self.readiness.become_failed(failure.error_code());
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;
    use std::time::Duration;

    use super::NodeStartup;
    use crate::{BackendReadinessState, ManualMonotonicClock, NodeStartBehavior, StartupMark, StartupMarks};
    use wdt_ipc_contract::BackendReadiness;

    fn startup() -> (NodeStartup, Arc<BackendReadinessState>, Arc<StartupMarks>) {
        let readiness = Arc::new(BackendReadinessState::starting());
        let marks = Arc::new(StartupMarks::in_memory(Arc::new(ManualMonotonicClock::starting_at(5))));
        (NodeStartup::new(readiness.clone(), marks.clone()), readiness, marks)
    }

    #[tokio::test]
    async fn a_trivial_start_reaches_ready_and_records_the_node_ready_mark() {
        let (startup, readiness, marks) = startup();

        startup.run(&NodeStartBehavior::Immediate).await;

        assert_eq!(readiness.current(), BackendReadiness::Ready);
        assert_eq!(marks.recorded_marks(), [StartupMark::NodeReady]);
    }

    #[tokio::test(start_paused = true)]
    async fn a_delayed_start_stays_starting_until_the_delay_ends() {
        let (startup, readiness, _marks) = startup();

        let pending = tokio::time::timeout(
            Duration::from_secs(1),
            startup.run(&NodeStartBehavior::DelayedBy(Duration::from_secs(5))),
        )
        .await;

        assert!(pending.is_err());
        assert_eq!(readiness.current(), BackendReadiness::Starting);
    }

    #[tokio::test]
    async fn a_failing_start_reaches_failed_with_the_code_and_records_no_node_ready_mark() {
        let (startup, readiness, marks) = startup();

        startup
            .run(&NodeStartBehavior::FailsWith("nodeStartFailed".to_owned()))
            .await;

        assert_eq!(
            readiness.current(),
            BackendReadiness::Failed {
                error_code: "nodeStartFailed".to_owned()
            }
        );
        assert_eq!(marks.recorded_marks(), [] as [StartupMark; 0]);
    }
}
