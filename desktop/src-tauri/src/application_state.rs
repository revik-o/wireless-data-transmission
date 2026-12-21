use std::sync::Arc;

use tauri::{Builder, Runtime};

use crate::{
    BackendReadinessState, FrontendReportState, StartupMarks, WindowReveal, application_information_command,
    backend_readiness_command, frontend_startup_report_commands, transfer_progress_command,
};

#[derive(Clone)]
pub struct ApplicationState {
    readiness: Arc<BackendReadinessState>,
    frontend_report: Arc<FrontendReportState>,
    startup_marks: Arc<StartupMarks>,
    window_reveal: Arc<WindowReveal>,
}

impl ApplicationState {
    pub fn new(startup_marks: Arc<StartupMarks>) -> Self {
        Self {
            readiness: Arc::new(BackendReadinessState::starting()),
            frontend_report: Arc::new(FrontendReportState::pending()),
            window_reveal: Arc::new(WindowReveal::new(startup_marks.clone())),
            startup_marks,
        }
    }

    pub fn readiness(&self) -> Arc<BackendReadinessState> {
        self.readiness.clone()
    }

    pub fn frontend_report(&self) -> Arc<FrontendReportState> {
        self.frontend_report.clone()
    }

    pub fn startup_marks(&self) -> Arc<StartupMarks> {
        self.startup_marks.clone()
    }

    pub fn window_reveal(&self) -> Arc<WindowReveal> {
        self.window_reveal.clone()
    }

    pub fn install_into<RuntimeKind: Runtime>(&self, builder: Builder<RuntimeKind>) -> Builder<RuntimeKind> {
        builder
            .manage(self.readiness.clone())
            .manage(self.frontend_report.clone())
            .manage(self.startup_marks.clone())
            .invoke_handler(tauri::generate_handler![
                application_information_command::get_application_information,
                backend_readiness_command::get_backend_readiness,
                transfer_progress_command::watch_transfer_progress,
                frontend_startup_report_commands::report_frontend_startup_mark,
                frontend_startup_report_commands::report_first_contentful_paint,
                frontend_startup_report_commands::report_content_security_policy_violation,
                frontend_startup_report_commands::report_frontend_startup_failure,
            ])
    }
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;

    use super::ApplicationState;
    use crate::application_origin::PROTOCOL_ORIGIN_URL;
    use crate::{IpcCommandNames, ManualMonotonicClock, StartupMark, StartupMarks};
    use serde_json::{Value, json};
    use tauri::ipc::{CallbackFn, InvokeBody};
    use tauri::test::{MockRuntime, get_ipc_response, mock_builder, mock_context, noop_assets};
    use tauri::webview::InvokeRequest;
    use tauri::{WebviewUrl, WebviewWindow, WebviewWindowBuilder};
    use wdt_ipc_contract::{ApplicationInformation, ApplicationPlatform, BackendReadiness};

    fn application_with_window() -> (ApplicationState, tauri::App<MockRuntime>, WebviewWindow<MockRuntime>) {
        let clock = Arc::new(ManualMonotonicClock::starting_at(2_000_000_000));
        let state = ApplicationState::new(Arc::new(StartupMarks::in_memory(clock)));
        let application = state
            .install_into(mock_builder())
            .build(mock_context(noop_assets()))
            .unwrap();
        let window = WebviewWindowBuilder::new(&application, "main", WebviewUrl::default())
            .build()
            .unwrap();
        (state, application, window)
    }

    fn invoke(window: &WebviewWindow<MockRuntime>, command: &str, body: Value) -> Result<Value, Value> {
        get_ipc_response(
            window,
            InvokeRequest {
                cmd: command.to_owned(),
                callback: CallbackFn(0),
                error: CallbackFn(1),
                url: PROTOCOL_ORIGIN_URL.parse().unwrap(),
                body: InvokeBody::Json(body),
                headers: tauri::http::HeaderMap::default(),
                invoke_key: tauri::test::INVOKE_KEY.to_string(),
            },
        )
        .map(|response| response.deserialize::<Value>().unwrap())
    }

    #[test]
    fn the_application_information_command_round_trips_a_typed_result() {
        let (_state, _application, window) = application_with_window();

        let response = invoke(&window, IpcCommandNames::GET_APPLICATION_INFORMATION, json!({})).unwrap();

        let information: ApplicationInformation = serde_json::from_value(response).unwrap();
        assert_eq!(information.version(), "2.0.0");
        assert_eq!(
            information.platform(),
            if cfg!(target_os = "windows") {
                ApplicationPlatform::Windows
            } else {
                ApplicationPlatform::Linux
            }
        );
    }

    #[test]
    fn the_readiness_query_follows_the_state() {
        let (state, _application, window) = application_with_window();

        let starting = invoke(&window, IpcCommandNames::GET_BACKEND_READINESS, json!({})).unwrap();
        state.readiness().become_ready();
        let ready = invoke(&window, IpcCommandNames::GET_BACKEND_READINESS, json!({})).unwrap();

        assert_eq!(starting, json!({"type": "starting"}));
        assert_eq!(
            serde_json::from_value::<BackendReadiness>(ready).unwrap(),
            BackendReadiness::Ready
        );
    }

    #[test]
    fn a_frontend_mark_is_stamped_and_the_bootstrap_mark_marks_the_frontend_as_reported() {
        let (state, _application, window) = application_with_window();

        invoke(
            &window,
            IpcCommandNames::REPORT_FRONTEND_STARTUP_MARK,
            json!({"mark": "translationsLoaded"}),
        )
        .unwrap();
        let before_bootstrap = state.frontend_report().current();
        invoke(
            &window,
            IpcCommandNames::REPORT_FRONTEND_STARTUP_MARK,
            json!({"mark": "applicationBootstrapped"}),
        )
        .unwrap();

        assert_eq!(before_bootstrap, crate::FrontendReport::Pending);
        assert_eq!(state.frontend_report().current(), crate::FrontendReport::Bootstrapped);
        assert_eq!(
            state.startup_marks().recorded_marks(),
            [StartupMark::TranslationsLoaded, StartupMark::ApplicationBootstrapped]
        );
    }

    #[test]
    fn a_first_contentful_paint_report_is_placed_on_the_monotonic_clock() {
        let (state, _application, window) = application_with_window();

        invoke(
            &window,
            IpcCommandNames::REPORT_FIRST_CONTENTFUL_PAINT,
            json!({"report": {"paintStartTimeMicroseconds": 60_000, "reportedAtMicroseconds": 100_000}}),
        )
        .unwrap();

        let entries = state.startup_marks().entries();
        assert_eq!(entries[0].mark(), StartupMark::FirstContentfulPaint);
        assert_eq!(entries[0].monotonic_nanoseconds(), 2_000_000_000 - 40_000_000);
    }

    #[test]
    fn a_policy_violation_report_becomes_a_trace_entry() {
        let (state, _application, window) = application_with_window();

        invoke(
            &window,
            IpcCommandNames::REPORT_CONTENT_SECURITY_POLICY_VIOLATION,
            json!({"report": {"violatedDirective": "style-src-attr", "blockedResource": "inline"}}),
        )
        .unwrap();

        assert_eq!(
            state.startup_marks().recorded_marks(),
            [StartupMark::ContentSecurityPolicyViolation]
        );
    }

    #[test]
    fn a_frontend_failure_report_reaches_the_frontend_report_state() {
        let (state, _application, window) = application_with_window();

        invoke(
            &window,
            IpcCommandNames::REPORT_FRONTEND_STARTUP_FAILURE,
            json!({"report": {"errorMessage": "bootstrap failed"}}),
        )
        .unwrap();

        assert_eq!(
            state.frontend_report().current(),
            crate::FrontendReport::Failed {
                error_message: wdt_ipc_contract::DiagnosticText::new("bootstrap failed")
            }
        );
    }

    #[test]
    fn a_malformed_mark_is_rejected_by_the_typed_command() {
        let (_state, _application, window) = application_with_window();

        let outcome = invoke(
            &window,
            IpcCommandNames::REPORT_FRONTEND_STARTUP_MARK,
            json!({"mark": "notAMark"}),
        );

        assert!(outcome.is_err());
    }

    #[test]
    fn an_unregistered_command_is_rejected() {
        let (_state, _application, window) = application_with_window();

        assert!(invoke(&window, "send_files", json!({})).is_err());
    }
}
