use std::sync::atomic::{AtomicBool, Ordering};

use tauri::{AppHandle, Emitter};
use windows_sys::Win32::Foundation::{LPARAM, WPARAM};
use windows_sys::Win32::UI::Shell::SUBCLASSPROC;
use windows_sys::Win32::UI::WindowsAndMessaging::{
    HTMAXBUTTON, SC_MAXIMIZE, SC_RESTORE, WM_NCDESTROY, WM_NCHITTEST, WM_NCLBUTTONDOWN,
    WM_NCLBUTTONUP, WM_NCMOUSEMOVE,
};

use super::native_calls::{self, WindowHandle};
use crate::error::WindowChromeError;
use crate::event_names::MAXIMIZE_BUTTON_HOVER_CHANGED;
use crate::geometry::PhysicalRectangle;

const OVERLAY_SUBCLASS_IDENTIFIER: usize = 0x5336;
const WM_NCMOUSELEAVE: u32 = 0x02A2;

struct OverlayState {
    application: AppHandle,
    parent: WindowHandle,
    is_hovered: AtomicBool,
}

pub struct SnapOverlay {
    window: usize,
}

fn overlay_procedure() -> SUBCLASSPROC {
    Some(subclass_procedure)
}

impl SnapOverlay {
    #[expect(unsafe_code)]
    pub fn create(
        parent: WindowHandle,
        application: AppHandle,
        bounds: PhysicalRectangle,
    ) -> Result<SnapOverlay, WindowChromeError> {
        let window = native_calls::create_child_overlay(parent, bounds)?;
        let state = Box::new(OverlayState {
            application,
            parent,
            is_hovered: AtomicBool::new(false),
        });
        let reference_data = Box::into_raw(state) as usize;
        if let Err(failure) = native_calls::install_subclass(
            window,
            overlay_procedure(),
            OVERLAY_SUBCLASS_IDENTIFIER,
            reference_data,
        ) {
            native_calls::destroy_window(window);
            unsafe { release_state(reference_data) };
            return Err(failure);
        }
        Ok(SnapOverlay {
            window: window as usize,
        })
    }

    pub fn follow(&self, bounds: PhysicalRectangle) -> Result<(), WindowChromeError> {
        native_calls::place_on_top(self.window as WindowHandle, bounds)
    }

    pub fn hide(&self) {
        native_calls::hide_window(self.window as WindowHandle);
    }
}

#[expect(unsafe_code)]
unsafe fn state_from<'a>(reference_data: usize) -> &'a OverlayState {
    unsafe { &*(reference_data as *const OverlayState) }
}

#[expect(unsafe_code)]
unsafe fn release_state(reference_data: usize) {
    drop(unsafe { Box::from_raw(reference_data as *mut OverlayState) });
}

fn set_hovered(state: &OverlayState, is_hovered: bool) {
    if state.is_hovered.swap(is_hovered, Ordering::Relaxed) != is_hovered {
        let _ = state
            .application
            .emit(MAXIMIZE_BUTTON_HOVER_CHANGED, is_hovered);
    }
}

#[expect(unsafe_code)]
unsafe extern "system" fn subclass_procedure(
    window: WindowHandle,
    message: u32,
    first_parameter: WPARAM,
    second_parameter: LPARAM,
    _subclass_identifier: usize,
    reference_data: usize,
) -> isize {
    let state = unsafe { state_from(reference_data) };
    match message {
        WM_NCHITTEST => HTMAXBUTTON as isize,
        WM_NCMOUSEMOVE => {
            if !state.is_hovered.load(Ordering::Relaxed) {
                native_calls::track_nonclient_leave(window);
            }
            set_hovered(state, true);
            0
        }
        WM_NCMOUSELEAVE => {
            set_hovered(state, false);
            0
        }
        WM_NCLBUTTONDOWN => 0,
        WM_NCLBUTTONUP => {
            let command = if native_calls::is_maximized(state.parent) {
                SC_RESTORE
            } else {
                SC_MAXIMIZE
            };
            native_calls::send_system_command(state.parent, command);
            0
        }
        WM_NCDESTROY => {
            native_calls::remove_subclass(window, overlay_procedure(), OVERLAY_SUBCLASS_IDENTIFIER);
            unsafe { release_state(reference_data) };
            native_calls::call_next_procedure(window, message, first_parameter, second_parameter)
        }
        _ => native_calls::call_next_procedure(window, message, first_parameter, second_parameter),
    }
}
