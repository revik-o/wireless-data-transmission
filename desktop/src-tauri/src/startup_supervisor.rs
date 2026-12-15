use crate::{StartupStallChoice, StartupStallPresenter, StartupSupervisionOutcome, StartupWatchdog};

pub struct StartupSupervisor<Presenter: StartupStallPresenter> {
    watchdog: StartupWatchdog,
    presenter: Presenter,
}

impl<Presenter: StartupStallPresenter> StartupSupervisor<Presenter> {
    pub fn new(watchdog: StartupWatchdog, presenter: Presenter) -> Self {
        Self { watchdog, presenter }
    }

    pub async fn supervise(&self) -> StartupSupervisionOutcome {
        loop {
            let Some(stall) = self.watchdog.wait_for_stall().await else {
                return StartupSupervisionOutcome::Settled;
            };
            tracing::warn!(?stall, "startup stalled");
            if self.presenter.present(&stall).await == StartupStallChoice::Quit {
                return StartupSupervisionOutcome::QuitRequested;
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;
    use std::sync::Mutex;
    use std::time::Duration;

    use super::StartupSupervisor;
    use crate::{
        BackendReadinessState, FrontendReportState, StartupStall, StartupStallChoice, StartupStallPresenter,
        StartupSupervisionOutcome, StartupWatchdog,
    };

    struct RecordingPresenter {
        answers: Mutex<Vec<StartupStallChoice>>,
        stalls_shown: Arc<Mutex<Vec<StartupStall>>>,
    }

    impl StartupStallPresenter for RecordingPresenter {
        fn present(&self, stall: &StartupStall) -> impl Future<Output = StartupStallChoice> + Send {
            self.stalls_shown.lock().unwrap().push(stall.clone());
            std::future::ready(self.answers.lock().unwrap().remove(0))
        }
    }

    struct Fixture {
        supervisor: StartupSupervisor<RecordingPresenter>,
        readiness: Arc<BackendReadinessState>,
        frontend_report: Arc<FrontendReportState>,
        stalls_shown: Arc<Mutex<Vec<StartupStall>>>,
    }

    fn fixture(answers: Vec<StartupStallChoice>) -> Fixture {
        let readiness = Arc::new(BackendReadinessState::starting());
        let frontend_report = Arc::new(FrontendReportState::pending());
        let stalls_shown = Arc::new(Mutex::new(Vec::new()));
        let watchdog = StartupWatchdog::new(readiness.clone(), frontend_report.clone(), Duration::from_secs(20));
        let presenter = RecordingPresenter {
            answers: Mutex::new(answers),
            stalls_shown: stalls_shown.clone(),
        };
        Fixture {
            supervisor: StartupSupervisor::new(watchdog, presenter),
            readiness,
            frontend_report,
            stalls_shown,
        }
    }

    #[tokio::test(start_paused = true)]
    async fn the_dialog_appears_after_twenty_seconds_when_the_frontend_never_reports() {
        let fixture = fixture(vec![StartupStallChoice::Quit]);
        fixture.readiness.become_ready();
        let started_at = tokio::time::Instant::now();

        let outcome = fixture.supervisor.supervise().await;

        assert_eq!(outcome, StartupSupervisionOutcome::QuitRequested);
        assert!(started_at.elapsed() >= Duration::from_secs(20));
        assert_eq!(
            fixture.stalls_shown.lock().unwrap().as_slice(),
            [StartupStall::TimedOut {
                is_backend_still_starting: false,
                has_frontend_reported: false
            }]
        );
    }

    #[tokio::test(start_paused = true)]
    async fn waiting_arms_the_watchdog_again_and_a_late_report_ends_supervision_without_a_second_dialog() {
        let fixture = fixture(vec![StartupStallChoice::Wait]);
        fixture.readiness.become_ready();
        let late_report = tokio::spawn({
            let frontend_report = fixture.frontend_report.clone();
            async move {
                tokio::time::sleep(Duration::from_secs(30)).await;
                frontend_report.report_bootstrapped();
            }
        });

        let outcome = fixture.supervisor.supervise().await;
        late_report.await.unwrap();

        assert_eq!(outcome, StartupSupervisionOutcome::Settled);
        assert_eq!(fixture.stalls_shown.lock().unwrap().len(), 1);
    }

    #[tokio::test(start_paused = true)]
    async fn no_dialog_appears_when_everything_settles() {
        let fixture = fixture(Vec::new());
        fixture.readiness.become_ready();
        fixture.frontend_report.report_bootstrapped();

        let outcome = fixture.supervisor.supervise().await;

        assert_eq!(outcome, StartupSupervisionOutcome::Settled);
        assert_eq!(fixture.stalls_shown.lock().unwrap().len(), 0);
    }
}
