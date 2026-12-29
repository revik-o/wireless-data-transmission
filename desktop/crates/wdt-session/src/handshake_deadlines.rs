use std::future::Future;
use std::time::Duration;

use tokio::time::{Instant, timeout_at};
use wdt_protocol::ProtocolTimeouts;

use crate::{HandshakeFailureKind, SessionError};

#[derive(Clone, Copy, Debug)]
pub struct HandshakeTimeouts {
    phase: Duration,
    frame: Duration,
}

impl Default for HandshakeTimeouts {
    fn default() -> Self {
        Self {
            phase: ProtocolTimeouts::HANDSHAKE_PHASE,
            frame: ProtocolTimeouts::HANDSHAKE_FRAME,
        }
    }
}

#[cfg(test)]
impl HandshakeTimeouts {
    pub(crate) fn for_a_loaded_machine() -> Self {
        Self {
            phase: Duration::from_secs(120),
            frame: Duration::from_secs(60),
        }
    }
}

#[derive(Clone, Copy, Debug)]
pub struct HandshakeDeadlines {
    phase_deadline: Instant,
    frame_timeout: Duration,
}

impl HandshakeDeadlines {
    pub fn starting_now(timeouts: HandshakeTimeouts) -> Self {
        Self {
            phase_deadline: Instant::now() + timeouts.phase,
            frame_timeout: timeouts.frame,
        }
    }

    pub fn phase_deadline(&self) -> Instant {
        self.phase_deadline
    }

    pub fn next_frame_deadline(&self) -> Instant {
        (Instant::now() + self.frame_timeout).min(self.phase_deadline)
    }

    pub async fn within<Outcome>(
        deadline: Instant,
        waiting: impl Future<Output = Result<Outcome, SessionError>>,
    ) -> Result<Outcome, SessionError> {
        let missed = || SessionError::Handshake(HandshakeFailureKind::HandshakeDeadline);
        let outcome = timeout_at(deadline, waiting).await.map_err(|_| missed())??;
        if Instant::now() >= deadline {
            return Err(missed());
        }
        Ok(outcome)
    }
}

#[cfg(test)]
mod tests {
    use std::time::Duration;

    use tokio::time::{Instant, sleep};

    use super::{HandshakeDeadlines, HandshakeTimeouts};
    use crate::{HandshakeFailureKind, SessionError};

    #[tokio::test(start_paused = true)]
    async fn the_frame_deadline_never_passes_the_phase_deadline() {
        let deadlines = HandshakeDeadlines::starting_now(HandshakeTimeouts::default());
        let started = Instant::now();

        assert_eq!(deadlines.next_frame_deadline(), started + Duration::from_secs(5));
        sleep(Duration::from_secs(7)).await;
        assert_eq!(deadlines.next_frame_deadline(), started + Duration::from_secs(10));
    }

    #[tokio::test(start_paused = true)]
    async fn an_event_exactly_at_the_deadline_counts_as_after_the_deadline() {
        let deadline = Instant::now() + Duration::from_secs(5);

        let outcome = HandshakeDeadlines::within(deadline, async {
            sleep(Duration::from_secs(5)).await;
            Ok(())
        })
        .await;

        assert!(matches!(
            outcome,
            Err(SessionError::Handshake(HandshakeFailureKind::HandshakeDeadline))
        ));
    }

    #[tokio::test(start_paused = true)]
    async fn an_event_one_millisecond_before_the_deadline_is_in_time() {
        let deadline = Instant::now() + Duration::from_secs(5);

        let outcome = HandshakeDeadlines::within(deadline, async {
            sleep(Duration::from_millis(4_999)).await;
            Ok(7)
        })
        .await;

        assert_eq!(outcome.unwrap(), 7);
    }
}
