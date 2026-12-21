mod native_calls;
mod snap_overlay;

use std::sync::{Arc, Mutex};

use tauri::{AppHandle, WebviewWindow};

use crate::button_layout::ButtonLayout;
use crate::button_layout_source::{LayoutSource, ResolvedButtonLayout};
use crate::double_click_action::DoubleClickAction;
use crate::error::WindowChromeError;
use crate::geometry::Rectangle;
use crate::main_thread::run_on_main_thread;
use crate::menu_placement::MenuPlacement;
use crate::platform_window_chrome::PlatformWindowChrome;
use crate::system_menu::system_menu_item_states;
use crate::windows_version::supports_snap_layouts;
use native_calls::WindowHandle;
use snap_overlay::SnapOverlay;

struct OverlaySlot {
    overlay: Option<SnapOverlay>,
    application: Option<AppHandle>,
}

pub struct WindowsWindowChrome {
    slot: Arc<Mutex<OverlaySlot>>,
}

impl WindowsWindowChrome {
    pub fn new() -> WindowsWindowChrome {
        WindowsWindowChrome {
            slot: Arc::new(Mutex::new(OverlaySlot {
                overlay: None,
                application: None,
            })),
        }
    }
}

impl Default for WindowsWindowChrome {
    fn default() -> WindowsWindowChrome {
        WindowsWindowChrome::new()
    }
}

fn handle_of(window: &WebviewWindow) -> Result<WindowHandle, WindowChromeError> {
    window
        .hwnd()
        .map(|handle| handle.0)
        .map_err(|failure| WindowChromeError::NativeWindow(failure.to_string()))
}

impl PlatformWindowChrome for WindowsWindowChrome {
    fn install(
        &self,
        _window: &WebviewWindow,
        application: AppHandle,
    ) -> Result<(), WindowChromeError> {
        if let Ok(mut slot) = self.slot.lock() {
            slot.application = Some(application);
        }
        Ok(())
    }

    fn show_window_menu(
        &self,
        window: &WebviewWindow,
        placement: MenuPlacement,
    ) -> Result<bool, WindowChromeError> {
        run_on_main_thread(window, move |window| {
            let handle = handle_of(window)?;
            let states = system_menu_item_states(
                native_calls::is_maximized(handle),
                native_calls::is_minimized(handle),
                native_calls::is_resizable(handle),
            );
            native_calls::show_system_menu(handle, states, placement)
        })
    }

    fn report_maximize_button(
        &self,
        window: &WebviewWindow,
        rectangle: Option<Rectangle>,
    ) -> Result<(), WindowChromeError> {
        if !supports_snap_layouts(native_calls::build_number()) {
            return Ok(());
        }
        let slot = Arc::clone(&self.slot);
        run_on_main_thread(window, move |window| {
            let handle = handle_of(window)?;
            let Ok(mut slot) = slot.lock() else {
                return Ok(());
            };
            let Some(rectangle) = rectangle else {
                if let Some(overlay) = &slot.overlay {
                    overlay.hide();
                }
                return Ok(());
            };
            let bounds = rectangle.to_physical_pixels(native_calls::dots_per_inch(handle));
            if let Some(overlay) = &slot.overlay {
                return overlay.follow(bounds);
            }
            let Some(application) = slot.application.clone() else {
                return Ok(());
            };
            slot.overlay = Some(SnapOverlay::create(handle, application, bounds)?);
            Ok(())
        })
    }

    fn read_button_layout(&self) -> ResolvedButtonLayout {
        ResolvedButtonLayout::builder()
            .layout(ButtonLayout::default())
            .source(LayoutSource::Default)
            .build()
    }

    fn read_double_click_action(&self) -> DoubleClickAction {
        DoubleClickAction::ToggleMaximize
    }
}
