use tauri::{Runtime, WebviewWindow, WindowEvent};

use crate::{SettingsFile, WindowPosition};

pub struct WindowGeometrySaver;

impl WindowGeometrySaver {
    pub fn attach<RuntimeKind: Runtime>(window: &WebviewWindow<RuntimeKind>, settings_file: SettingsFile) {
        let observed_window = window.clone();
        window.on_window_event(move |event| {
            if matches!(event, WindowEvent::CloseRequested { .. }) {
                Self::save(&observed_window, &settings_file);
            }
        });
    }

    fn save<RuntimeKind: Runtime>(window: &WebviewWindow<RuntimeKind>, settings_file: &SettingsFile) {
        if window.is_minimized().unwrap_or(false) {
            return;
        }
        let Some(observation) = Self::observe(window) else {
            return;
        };
        let outcome = settings_file.update_window(|previous| {
            previous.after_close(observation.is_maximized, observation.extent, observation.position)
        });
        if let Err(failure) = outcome {
            tracing::warn!(%failure, "the window geometry was not saved");
        }
    }

    fn observe<RuntimeKind: Runtime>(window: &WebviewWindow<RuntimeKind>) -> Option<WindowObservation> {
        let is_maximized = window.is_maximized().ok()?;
        let scale_factor = window.scale_factor().ok()?;
        let extent = window.inner_size().ok()?.to_logical::<u32>(scale_factor);
        let position = window
            .outer_position()
            .ok()
            .map(|position| position.to_logical::<i32>(scale_factor))
            .map(|position| WindowPosition {
                horizontal_logical_pixels: position.x,
                vertical_logical_pixels: position.y,
            });
        Some(WindowObservation {
            is_maximized,
            extent: (extent.width, extent.height),
            position,
        })
    }
}

struct WindowObservation {
    is_maximized: bool,
    extent: (u32, u32),
    position: Option<WindowPosition>,
}
