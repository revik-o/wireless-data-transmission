use tauri::{AppHandle, Manager, Runtime};

use crate::{LaunchArguments, MainWindowFactory};

pub fn handle_second_launch<RuntimeKind: Runtime>(
    application: &AppHandle<RuntimeKind>,
    arguments: Vec<String>,
    _working_directory: String,
) {
    let launch_arguments = LaunchArguments::parse(arguments.into_iter().skip(1));
    tracing::info!(
        file_count = launch_arguments.file_paths().len(),
        "a second launch handed over its arguments"
    );
    let Some(window) = application.get_webview_window(MainWindowFactory::LABEL) else {
        return;
    };
    if let Err(failure) = window.unminimize().and_then(|()| window.set_focus()) {
        tracing::warn!(%failure, "the running window could not be brought to the front");
    }
}
