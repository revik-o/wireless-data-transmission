use crate::{ApplicationError, NodeStartBehavior};

#[derive(Debug)]
pub struct StandInNode;

impl StandInNode {
    pub async fn start(behavior: &NodeStartBehavior) -> Result<Self, ApplicationError> {
        match behavior {
            NodeStartBehavior::Immediate => Ok(Self),
            NodeStartBehavior::DelayedBy(delay) => {
                tokio::time::sleep(*delay).await;
                Ok(Self)
            }
            NodeStartBehavior::FailsWith(error_code) => Err(ApplicationError::NodeStartFailed {
                error_code: error_code.clone(),
            }),
        }
    }
}

#[cfg(test)]
mod tests {
    use std::time::Duration;

    use super::StandInNode;
    use crate::{ApplicationError, NodeStartBehavior};

    #[tokio::test]
    async fn an_immediate_start_succeeds() {
        assert!(StandInNode::start(&NodeStartBehavior::Immediate).await.is_ok());
    }

    #[tokio::test(start_paused = true)]
    async fn a_delayed_start_completes_only_after_the_delay() {
        let started_at = tokio::time::Instant::now();

        StandInNode::start(&NodeStartBehavior::DelayedBy(Duration::from_secs(3)))
            .await
            .unwrap();

        assert!(started_at.elapsed() >= Duration::from_secs(3));
    }

    #[tokio::test]
    async fn a_failing_start_returns_its_code() {
        let outcome = StandInNode::start(&NodeStartBehavior::FailsWith("diskFull".to_owned())).await;

        assert!(matches!(
            outcome,
            Err(ApplicationError::NodeStartFailed { error_code }) if error_code == "diskFull"
        ));
    }
}
