use std::sync::Mutex;

use futures::Stream;
use wdt_eventstream::ObservableState;
use wdt_ipc_contract::DiagnosticText;

use crate::FrontendReport;

#[derive(Debug)]
pub struct FrontendReportState {
    report: ObservableState<FrontendReport>,
    transition: Mutex<()>,
}

impl FrontendReportState {
    pub fn pending() -> Self {
        Self {
            report: ObservableState::new(FrontendReport::Pending),
            transition: Mutex::new(()),
        }
    }

    pub fn current(&self) -> FrontendReport {
        self.report.current()
    }

    pub fn subscribe(&self) -> impl Stream<Item = FrontendReport> + Send + use<> {
        self.report.subscribe()
    }

    pub fn report_bootstrapped(&self) {
        let _transition = self
            .transition
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        if self.report.current() == FrontendReport::Pending {
            self.report.replace(FrontendReport::Bootstrapped);
        }
    }

    pub fn report_failure(&self, error_message: DiagnosticText) {
        let _transition = self
            .transition
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        self.report.replace(FrontendReport::Failed { error_message });
    }
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;

    use wdt_ipc_contract::DiagnosticText;

    use super::FrontendReportState;
    use crate::FrontendReport;

    fn failure(text: &str) -> FrontendReport {
        FrontendReport::Failed {
            error_message: DiagnosticText::new(text),
        }
    }

    #[test]
    fn a_new_state_is_pending() {
        assert_eq!(FrontendReportState::pending().current(), FrontendReport::Pending);
    }

    #[test]
    fn the_bootstrap_report_changes_pending_to_bootstrapped() {
        let state = FrontendReportState::pending();

        state.report_bootstrapped();

        assert_eq!(state.current(), FrontendReport::Bootstrapped);
    }

    #[test]
    fn a_failure_report_wins_and_a_later_bootstrap_report_does_not_hide_the_failure() {
        let state = FrontendReportState::pending();

        state.report_failure(DiagnosticText::new("bootstrap failed"));
        state.report_bootstrapped();

        assert_eq!(state.current(), failure("bootstrap failed"));
    }

    #[test]
    fn racing_bootstrap_and_failure_reports_always_end_in_the_failure() {
        for _ in 0..200 {
            let state = Arc::new(FrontendReportState::pending());
            let bootstrapping = {
                let state = state.clone();
                std::thread::spawn(move || state.report_bootstrapped())
            };
            let failing = {
                let state = state.clone();
                std::thread::spawn(move || state.report_failure(DiagnosticText::new("late failure")))
            };

            bootstrapping.join().unwrap();
            failing.join().unwrap();

            assert_eq!(state.current(), failure("late failure"));
        }
    }
}
