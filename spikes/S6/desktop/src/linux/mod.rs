mod settings_portal;
mod window_menu;

use std::path::PathBuf;
use std::sync::Mutex;

use tauri::{AppHandle, Emitter, WebviewWindow};

use crate::button_layout::{
    from_gnome_button_layout, from_portal_placement, parse_kwinrc_button_keys,
};
use crate::button_layout_source::{LayoutInputs, ResolvedButtonLayout, resolve_button_layout};
use crate::double_click_action::DoubleClickAction;
use crate::error::WindowChromeError;
use crate::event_names::BUTTON_LAYOUT_CHANGED;
use crate::geometry::Rectangle;
use crate::main_thread::run_on_main_thread;
use crate::menu_placement::MenuPlacement;
use crate::platform_window_chrome::PlatformWindowChrome;
use settings_portal::{
    BUTTON_LAYOUT_KEY, BUTTON_PLACEMENT_KEY, DOUBLE_CLICK_KEY, SettingsPortal,
    WINDOW_MANAGER_NAMESPACE,
};

pub struct LinuxWindowChrome {
    portal: Mutex<Option<SettingsPortal>>,
}

impl LinuxWindowChrome {
    pub fn new() -> LinuxWindowChrome {
        LinuxWindowChrome {
            portal: Mutex::new(SettingsPortal::connect().ok()),
        }
    }
}

impl Default for LinuxWindowChrome {
    fn default() -> LinuxWindowChrome {
        LinuxWindowChrome::new()
    }
}

fn kwinrc_path() -> Option<PathBuf> {
    let configuration_directory = std::env::var_os("XDG_CONFIG_HOME")
        .map(PathBuf::from)
        .or_else(|| std::env::var_os("HOME").map(|home| PathBuf::from(home).join(".config")))?;
    Some(configuration_directory.join("kwinrc"))
}

fn is_kde_session() -> bool {
    std::env::var("XDG_CURRENT_DESKTOP").is_ok_and(|desktop| desktop.contains("KDE"))
}

impl PlatformWindowChrome for LinuxWindowChrome {
    fn install(
        &self,
        window: &WebviewWindow,
        application: AppHandle,
    ) -> Result<(), WindowChromeError> {
        window
            .with_webview(|platform_webview| {
                window_menu::capture_secondary_presses(&platform_webview.inner());
            })
            .map_err(|failure| WindowChromeError::NativeWindow(failure.to_string()))?;
        std::thread::spawn(move || {
            let Ok(portal) = SettingsPortal::connect() else {
                return;
            };
            let _ = portal.wait_for_setting_changes(|change| {
                let _ = application.emit(
                    BUTTON_LAYOUT_CHANGED,
                    format!("{}:{}", change.namespace, change.key),
                );
            });
        });
        Ok(())
    }

    fn show_window_menu(
        &self,
        window: &WebviewWindow,
        placement: MenuPlacement,
    ) -> Result<bool, WindowChromeError> {
        if placement == MenuPlacement::WindowOrigin {
            return Ok(false);
        }
        run_on_main_thread(window, |window| {
            let gtk_window = window
                .gtk_window()
                .map_err(|failure| WindowChromeError::NativeWindow(failure.to_string()))?;
            window_menu::show_for_last_press(&gtk_window)
        })
    }

    fn report_maximize_button(
        &self,
        _window: &WebviewWindow,
        _rectangle: Option<Rectangle>,
    ) -> Result<(), WindowChromeError> {
        Ok(())
    }

    fn read_button_layout(&self) -> ResolvedButtonLayout {
        let guard = self.portal.lock();
        let portal = guard.as_ref().ok().and_then(|slot| slot.as_ref());
        let mut portal_failure = None;
        let mut placement = None;
        let mut gnome_layout = None;
        match portal {
            Some(portal) => {
                match portal.read_button_placement() {
                    Ok((leading, trailing)) => {
                        placement = from_portal_placement(&leading, &trailing);
                    }
                    Err(failure) => {
                        portal_failure = Some(format!("{BUTTON_PLACEMENT_KEY}: {failure}"))
                    }
                }
                if placement.is_none() {
                    match portal.read_string(WINDOW_MANAGER_NAMESPACE, BUTTON_LAYOUT_KEY) {
                        Ok(setting) => gnome_layout = from_gnome_button_layout(&setting),
                        Err(failure) => {
                            portal_failure.get_or_insert(format!("{BUTTON_LAYOUT_KEY}: {failure}"));
                        }
                    }
                }
            }
            None => portal_failure = Some("no session bus connection".to_string()),
        }
        let is_kde_session = is_kde_session();
        let kwinrc_keys = kwinrc_path()
            .filter(|_| is_kde_session)
            .and_then(|path| std::fs::read_to_string(path).ok())
            .map(|contents| parse_kwinrc_button_keys(&contents));
        resolve_button_layout(
            LayoutInputs::builder()
                .is_kde_session(is_kde_session)
                .maybe_portal_placement(placement)
                .maybe_portal_gnome_layout(gnome_layout)
                .maybe_kwinrc_keys(kwinrc_keys)
                .maybe_portal_failure(portal_failure)
                .build(),
        )
    }

    fn read_double_click_action(&self) -> DoubleClickAction {
        let guard = self.portal.lock();
        guard
            .as_ref()
            .ok()
            .and_then(|slot| slot.as_ref())
            .and_then(|portal| {
                portal
                    .read_string(WINDOW_MANAGER_NAMESPACE, DOUBLE_CLICK_KEY)
                    .ok()
            })
            .map_or(DoubleClickAction::ToggleMaximize, |value| {
                DoubleClickAction::from_setting_value(&value)
            })
    }
}
