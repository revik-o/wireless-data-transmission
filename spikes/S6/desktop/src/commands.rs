use serde_json::Value;
use tauri::{State, WebviewWindow};

use crate::button_layout_source::ResolvedButtonLayout;
use crate::double_click_action::DoubleClickAction;
use crate::error::WindowChromeError;
use crate::geometry::Rectangle;
use crate::measurement_log::MeasurementLog;
use crate::menu_placement::MenuPlacement;
use crate::platform_window_chrome::PlatformWindowChrome;

pub struct ChromeState {
    pub chrome: Box<dyn PlatformWindowChrome>,
    pub log: MeasurementLog,
}

fn native_failure(failure: tauri::Error) -> WindowChromeError {
    WindowChromeError::NativeWindow(failure.to_string())
}

#[tauri::command]
pub async fn read_button_layout(
    state: State<'_, ChromeState>,
) -> Result<ResolvedButtonLayout, WindowChromeError> {
    Ok(state.chrome.read_button_layout())
}

#[tauri::command]
pub async fn read_double_click_action(
    state: State<'_, ChromeState>,
) -> Result<DoubleClickAction, WindowChromeError> {
    Ok(state.chrome.read_double_click_action())
}

#[tauri::command]
pub async fn handle_title_bar_double_click(
    window: WebviewWindow,
    state: State<'_, ChromeState>,
) -> Result<DoubleClickAction, WindowChromeError> {
    let action = state.chrome.read_double_click_action();
    match action {
        DoubleClickAction::ToggleMaximize => {
            if window.is_maximized().map_err(native_failure)? {
                window.unmaximize().map_err(native_failure)?;
            } else {
                window.maximize().map_err(native_failure)?;
            }
        }
        DoubleClickAction::Minimize => window.minimize().map_err(native_failure)?,
        DoubleClickAction::Menu => {
            state
                .chrome
                .show_window_menu(&window, MenuPlacement::Pointer)?;
        }
        DoubleClickAction::Nothing => {}
    }
    Ok(action)
}

#[tauri::command]
pub async fn show_window_menu(
    window: WebviewWindow,
    state: State<'_, ChromeState>,
    placement: Option<MenuPlacement>,
) -> Result<bool, WindowChromeError> {
    state
        .chrome
        .show_window_menu(&window, placement.unwrap_or_default())
}

#[tauri::command]
pub async fn report_maximize_button_rectangle(
    window: WebviewWindow,
    state: State<'_, ChromeState>,
    rectangle: Option<Rectangle>,
) -> Result<(), WindowChromeError> {
    state.chrome.report_maximize_button(&window, rectangle)
}

#[tauri::command]
pub async fn record_measurement(
    state: State<'_, ChromeState>,
    kind: String,
    detail: Value,
) -> Result<(), WindowChromeError> {
    state.log.record(&kind, detail)
}
