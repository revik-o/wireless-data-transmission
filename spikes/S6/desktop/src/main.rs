use std::process::ExitCode;

use tauri::Manager;
use wdt_spike_s6::commands::{self, ChromeState};
use wdt_spike_s6::current_platform_chrome;
use wdt_spike_s6::measurement_log::MeasurementLog;

fn run() -> Result<(), Box<dyn std::error::Error>> {
    let state = ChromeState {
        chrome: current_platform_chrome(),
        log: MeasurementLog::from_environment()?,
    };
    tauri::Builder::default()
        .manage(state)
        .invoke_handler(tauri::generate_handler![
            commands::read_button_layout,
            commands::read_double_click_action,
            commands::handle_title_bar_double_click,
            commands::show_window_menu,
            commands::report_maximize_button_rectangle,
            commands::record_measurement,
        ])
        .setup(|application| {
            let window = application
                .get_webview_window("main")
                .ok_or("the main window is missing")?;
            if std::env::var_os("S6_DECORATED").is_some() {
                window.set_decorations(true)?;
            }
            if std::env::var_os("S6_BACKDROP").is_some() {
                window.maximize()?;
                window.eval("document.documentElement.style.background='#f2f2f2';document.body.style.background='#f2f2f2';document.body.replaceChildren();")?;
                return Ok(());
            }
            let state = application.state::<ChromeState>();
            state
                .chrome
                .install(&window, application.handle().clone())?;
            Ok(())
        })
        .run(tauri::generate_context!())?;
    Ok(())
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(failure) => {
            eprintln!("{failure}");
            ExitCode::FAILURE
        }
    }
}
