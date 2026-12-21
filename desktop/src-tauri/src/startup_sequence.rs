use std::path::Path;

use futures::StreamExt;
use tauri::{App, Emitter, Runtime, WebviewWindow};

use crate::{
    ApplicationError, ApplicationState, DebugStartupHooks, DialogStartupStallPresenter, IpcEventNames,
    MainWindowFactory, MonitorBounds, NodeStartup, SettingsFile, StartupMark, StartupSupervisionOutcome,
    StartupSupervisor, StartupWatchdog, WindowGeometrySaver, WindowReveal,
};

pub struct StartupSequence {
    state: ApplicationState,
    hooks: DebugStartupHooks,
}

impl StartupSequence {
    pub fn new(state: ApplicationState, hooks: DebugStartupHooks) -> Self {
        Self { state, hooks }
    }

    pub fn run<RuntimeKind: Runtime>(
        self,
        application: &mut App<RuntimeKind>,
        settings_directory: &Path,
        monitors: &[MonitorBounds],
    ) -> Result<(), ApplicationError> {
        let startup_marks = self.state.startup_marks();
        let settings_file = SettingsFile::in_directory(settings_directory);
        let settings = settings_file.read();
        let language = settings
            .language
            .effective_language(|| sys_locale::get_locales().collect());
        startup_marks.record(StartupMark::SettingsRead);

        self.hooks.wait_before_window_creation();
        let window = MainWindowFactory::build(application, &settings.window, monitors, language)?;
        startup_marks.record(StartupMark::WindowCreated);
        self.spawn_window_reveal_fallback(&window);

        application.handle().plugin(tauri_plugin_dialog::init())?;
        WindowGeometrySaver::attach(&window, settings_file);
        self.spawn_readiness_forwarder(application);
        self.spawn_supervisor(application);
        self.spawn_node_startup();
        Ok(())
    }

    fn spawn_window_reveal_fallback<RuntimeKind: Runtime>(&self, window: &WebviewWindow<RuntimeKind>) {
        let window_reveal = self.state.window_reveal();
        let revealable_window = window.as_ref().window();
        tauri::async_runtime::spawn(async move {
            window_reveal
                .reveal_after(WindowReveal::FALLBACK_DELAY, &revealable_window)
                .await;
        });
    }

    fn spawn_readiness_forwarder<RuntimeKind: Runtime>(&self, application: &App<RuntimeKind>) {
        let application_handle = application.handle().clone();
        let readiness_changes = self.state.readiness().subscribe();
        tauri::async_runtime::spawn(readiness_changes.for_each(move |readiness| {
            if let Err(failure) = application_handle.emit(IpcEventNames::BACKEND_READINESS_CHANGED, &readiness) {
                tracing::warn!(%failure, "the readiness event could not be sent");
            }
            std::future::ready(())
        }));
    }

    fn spawn_supervisor<RuntimeKind: Runtime>(&self, application: &App<RuntimeKind>) {
        let application_handle = application.handle().clone();
        let supervisor = StartupSupervisor::new(
            StartupWatchdog::new(
                self.state.readiness(),
                self.state.frontend_report(),
                self.hooks.watchdog_timeout(),
            ),
            DialogStartupStallPresenter::new(application_handle.clone()),
        );
        tauri::async_runtime::spawn(async move {
            if supervisor.supervise().await == StartupSupervisionOutcome::QuitRequested {
                application_handle.exit(StartupSupervisionOutcome::QUIT_EXIT_CODE);
            }
        });
    }

    fn spawn_node_startup(&self) {
        let node_startup = NodeStartup::new(self.state.readiness(), self.state.startup_marks());
        let behavior = self.hooks.node_start_behavior().clone();
        tauri::async_runtime::spawn(async move {
            node_startup.run(&behavior).await;
        });
    }
}

#[cfg(test)]
mod tests {
    use std::path::PathBuf;
    use std::sync::mpsc;
    use std::time::Duration;

    use tauri::test::{mock_builder, mock_context, noop_assets};
    use tauri::{Listener, Manager};
    use wdt_ipc_contract::BackendReadiness;

    use super::StartupSequence;
    use crate::{
        ApplicationSettings, ApplicationState, DebugStartupHooks, LanguagePreference, ManualMonotonicClock,
        NodeStartBehavior, SettingsFile, StartupMark, StartupMarks,
    };

    const WAIT: Duration = Duration::from_secs(5);

    fn settings_directory(name: &str, language: LanguagePreference) -> PathBuf {
        let directory = std::env::temp_dir().join(format!("wdt-sequence-{name}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&directory);
        std::fs::create_dir_all(&directory).unwrap();
        let settings = ApplicationSettings {
            language,
            ..ApplicationSettings::default()
        };
        std::fs::write(
            directory.join(SettingsFile::FILE_NAME),
            serde_json::to_vec(&settings).unwrap(),
        )
        .unwrap();
        directory
    }

    fn started_application(
        name: &str,
        language: LanguagePreference,
        behavior: NodeStartBehavior,
    ) -> (
        tauri::App<tauri::test::MockRuntime>,
        ApplicationState,
        mpsc::Receiver<String>,
    ) {
        let clock = std::sync::Arc::new(ManualMonotonicClock::starting_at(1));
        let state = ApplicationState::new(std::sync::Arc::new(StartupMarks::in_memory(clock)));
        let mut application = state
            .install_into(mock_builder())
            .build(mock_context(noop_assets()))
            .unwrap();
        let (event_sender, event_receiver) = mpsc::channel();
        application.listen(crate::IpcEventNames::BACKEND_READINESS_CHANGED, move |event| {
            let _ = event_sender.send(event.payload().to_owned());
        });
        let hooks = DebugStartupHooks::builder()
            .node_start_behavior(behavior)
            .watchdog_timeout(Duration::from_secs(3600))
            .build();
        StartupSequence::new(state.clone(), hooks)
            .run(&mut application, &settings_directory(name, language), &[])
            .unwrap();
        (application, state, event_receiver)
    }

    fn wait_for_payload(event_receiver: &mpsc::Receiver<String>, expected: &str) {
        loop {
            let payload = event_receiver.recv_timeout(WAIT).unwrap();
            if payload == expected {
                return;
            }
        }
    }

    #[test]
    fn the_window_exists_with_the_saved_language_in_its_start_url_before_the_node_is_ready() {
        let (application, state, _events) = started_application(
            "url",
            LanguagePreference::Ukrainian,
            NodeStartBehavior::DelayedBy(Duration::from_secs(3600)),
        );

        let window = application.get_webview_window("main").unwrap();

        assert!(window.url().unwrap().as_str().contains("language=uk"));
        assert_eq!(state.readiness().current(), BackendReadiness::Starting);
        assert_eq!(
            state.startup_marks().recorded_marks(),
            [StartupMark::SettingsRead, StartupMark::WindowCreated]
        );
    }

    #[test]
    fn the_dialog_plugin_is_registered_after_the_window_exists() {
        let state = ApplicationState::new(std::sync::Arc::new(StartupMarks::in_memory(std::sync::Arc::new(
            ManualMonotonicClock::starting_at(1),
        ))));
        let mut application = state
            .install_into(mock_builder())
            .build(mock_context(noop_assets()))
            .unwrap();
        let (observation_sender, observation_receiver) = mpsc::channel();
        let observing_handle = application.handle().clone();
        application.listen("tauri://window-created", move |_event| {
            let _ = observation_sender.send(observing_handle.remove_plugin("dialog"));
        });
        let hooks = DebugStartupHooks::builder()
            .node_start_behavior(NodeStartBehavior::Immediate)
            .watchdog_timeout(Duration::from_secs(3600))
            .build();

        StartupSequence::new(state, hooks)
            .run(
                &mut application,
                &settings_directory("plugin-order", LanguagePreference::English),
                &[],
            )
            .unwrap();

        let was_registered_when_the_window_was_created = observation_receiver.recv_timeout(WAIT).unwrap();
        assert!(!was_registered_when_the_window_was_created);
        assert!(application.handle().remove_plugin("dialog"));
    }

    #[test]
    fn a_trivial_node_reaches_ready_and_the_event_reaches_listeners() {
        let (_application, state, events) =
            started_application("ready", LanguagePreference::English, NodeStartBehavior::Immediate);

        wait_for_payload(&events, "{\"type\":\"ready\"}");

        assert_eq!(state.readiness().current(), BackendReadiness::Ready);
        assert!(
            state
                .startup_marks()
                .recorded_marks()
                .ends_with(&[StartupMark::NodeReady])
        );
    }

    #[test]
    fn a_failing_node_reaches_failed_and_the_event_carries_the_code() {
        let (_application, state, events) = started_application(
            "failed",
            LanguagePreference::English,
            NodeStartBehavior::FailsWith("nodeStartFailed".to_owned()),
        );

        wait_for_payload(&events, "{\"type\":\"failed\",\"errorCode\":\"nodeStartFailed\"}");

        assert_eq!(
            state.readiness().current(),
            BackendReadiness::Failed {
                error_code: "nodeStartFailed".to_owned()
            }
        );
    }
}
