use std::sync::Arc;
use std::time::Duration;

use futures::future::{Either, join, select};
use futures::{Stream, StreamExt};
use wdt_ipc_contract::BackendReadiness;

use crate::{BackendReadinessState, FrontendReport, FrontendReportState, StartupStall};

pub struct StartupWatchdog {
    readiness: Arc<BackendReadinessState>,
    frontend_report: Arc<FrontendReportState>,
    timeout: Duration,
}

impl StartupWatchdog {
    pub fn new(
        readiness: Arc<BackendReadinessState>,
        frontend_report: Arc<FrontendReportState>,
        timeout: Duration,
    ) -> Self {
        Self {
            readiness,
            frontend_report,
            timeout,
        }
    }

    pub async fn wait_for_stall(&self) -> Option<StartupStall> {
        let backend_settled = first_matching(self.readiness.subscribe(), |readiness| {
            *readiness != BackendReadiness::Starting
        });
        let frontend_bootstrapped = first_matching(self.frontend_report.subscribe(), |report| {
            *report == FrontendReport::Bootstrapped
        });
        let frontend_failure = async {
            let mut failures = Box::pin(self.frontend_report.subscribe().filter_map(|report| {
                std::future::ready(match report {
                    FrontendReport::Failed { error_message } => Some(error_message),
                    FrontendReport::Pending | FrontendReport::Bootstrapped => None,
                })
            }));
            failures.next().await
        };
        let both_settled = join(backend_settled, frontend_bootstrapped);
        let timed_out = Box::pin(tokio::time::timeout(self.timeout, both_settled));
        match select(Box::pin(frontend_failure), timed_out).await {
            Either::Left((Some(error_message), _)) => Some(StartupStall::FrontendFailed { error_message }),
            Either::Left((None, _)) | Either::Right((Ok(_), _)) => None,
            Either::Right((Err(_), _)) => Some(StartupStall::TimedOut {
                is_backend_still_starting: self.readiness.current() == BackendReadiness::Starting,
                has_frontend_reported: self.frontend_report.current() == FrontendReport::Bootstrapped,
            }),
        }
    }
}

async fn first_matching<Item>(stream: impl Stream<Item = Item>, matches: impl Fn(&Item) -> bool) {
    let mut matching = Box::pin(stream.filter(|item| std::future::ready(matches(item))));
    matching.next().await;
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;
    use std::time::Duration;

    use wdt_ipc_contract::DiagnosticText;

    use super::StartupWatchdog;
    use crate::{BackendReadinessState, FrontendReportState, StartupStall};

    const TIMEOUT: Duration = Duration::from_secs(20);

    fn watchdog() -> (StartupWatchdog, Arc<BackendReadinessState>, Arc<FrontendReportState>) {
        let readiness = Arc::new(BackendReadinessState::starting());
        let frontend_report = Arc::new(FrontendReportState::pending());
        (
            StartupWatchdog::new(readiness.clone(), frontend_report.clone(), TIMEOUT),
            readiness,
            frontend_report,
        )
    }

    #[tokio::test(start_paused = true)]
    async fn nothing_is_reported_when_both_sides_settle_in_time() {
        let (watchdog, readiness, frontend_report) = watchdog();

        readiness.become_ready();
        frontend_report.report_bootstrapped();

        assert_eq!(watchdog.wait_for_stall().await, None);
    }

    #[tokio::test(start_paused = true)]
    async fn a_backend_that_is_still_starting_after_the_timeout_is_a_stall() {
        let (watchdog, _readiness, frontend_report) = watchdog();
        frontend_report.report_bootstrapped();

        let stall = watchdog.wait_for_stall().await;

        assert_eq!(
            stall,
            Some(StartupStall::TimedOut {
                is_backend_still_starting: true,
                has_frontend_reported: true
            })
        );
    }

    #[tokio::test(start_paused = true)]
    async fn a_missing_frontend_report_after_the_timeout_is_a_stall() {
        let (watchdog, readiness, _frontend_report) = watchdog();
        readiness.become_ready();

        let stall = watchdog.wait_for_stall().await;

        assert_eq!(
            stall,
            Some(StartupStall::TimedOut {
                is_backend_still_starting: false,
                has_frontend_reported: false
            })
        );
    }

    #[tokio::test(start_paused = true)]
    async fn a_failed_backend_with_a_rendered_frontend_is_not_a_stall() {
        let (watchdog, readiness, frontend_report) = watchdog();
        readiness.become_failed("nodeStartFailed".to_owned());
        frontend_report.report_bootstrapped();

        assert_eq!(watchdog.wait_for_stall().await, None);
    }

    #[tokio::test(start_paused = true)]
    async fn a_frontend_failure_is_a_stall_at_once() {
        let (watchdog, _readiness, frontend_report) = watchdog();
        frontend_report.report_failure(DiagnosticText::new("bootstrap failed"));
        let started_at = tokio::time::Instant::now();

        let stall = watchdog.wait_for_stall().await;

        assert_eq!(
            stall,
            Some(StartupStall::FrontendFailed {
                error_message: DiagnosticText::new("bootstrap failed")
            })
        );
        assert!(started_at.elapsed() < TIMEOUT);
    }

    #[tokio::test(start_paused = true)]
    async fn the_stall_comes_only_after_the_full_timeout() {
        let (watchdog, _readiness, _frontend_report) = watchdog();
        let started_at = tokio::time::Instant::now();

        let stall = watchdog.wait_for_stall().await;

        assert!(stall.is_some());
        assert!(started_at.elapsed() >= TIMEOUT);
    }
}
