use std::path::Path;
use std::sync::Arc;

use tauri::Manager;
use tauri::webview::PageLoadEvent;
use wdt_platform_clock::SystemMonotonicClock;

use crate::{
    ApplicationError, ApplicationState, DebugStartupHooks, LaunchArguments, Logging, MainWindowFactory, MonitorListing,
    StartupHardening, StartupMark, StartupMarks, StartupSequence, handle_second_launch,
};

pub struct ApplicationRunner;

impl ApplicationRunner {
    pub fn run() -> Result<(), ApplicationError> {
        let startup_marks = Arc::new(StartupMarks::in_memory(Arc::new(SystemMonotonicClock)));
        startup_marks.record(StartupMark::ProcessEntered);
        Logging::install()?;
        StartupHardening::apply();
        Self::attach_requested_trace_file(&startup_marks);
        let launch_arguments = LaunchArguments::parse(std::env::args().skip(1));
        tracing::debug!(
            file_count = launch_arguments.file_paths().len(),
            "launch arguments parsed"
        );

        let state = ApplicationState::new(startup_marks.clone());
        let sequence = StartupSequence::new(state.clone(), DebugStartupHooks::from_process_environment());
        let page_load_marks = startup_marks.clone();
        let window_reveal = state.window_reveal();
        let builder = tauri::Builder::default()
            .plugin(tauri_plugin_single_instance::init(handle_second_launch))
            .on_page_load(move |webview, payload| {
                if webview.label() != MainWindowFactory::LABEL {
                    return;
                }
                if payload.event() == PageLoadEvent::Started {
                    page_load_marks.record(StartupMark::PageLoadStarted);
                }
                window_reveal.reveal_on_page_load(payload.event(), &webview.window());
            });
        state
            .install_into(builder)
            .setup(move |application| {
                let settings_directory = application.path().app_config_dir()?;
                let monitors = MonitorListing::of(application);
                sequence.run(application, &settings_directory, &monitors)?;
                Ok(())
            })
            .run(tauri::generate_context!())?;
        Ok(())
    }

    fn attach_requested_trace_file(startup_marks: &StartupMarks) {
        let Some(trace_path) = std::env::var_os(StartupMarks::TRACE_VARIABLE) else {
            return;
        };
        if let Err(failure) = startup_marks.attach_trace_file(Path::new(&trace_path)) {
            tracing::warn!(%failure, "the startup trace file was refused, the marks stay in memory");
        }
    }
}
