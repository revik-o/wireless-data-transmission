pub mod button_layout;
pub mod button_layout_source;
pub mod commands;
pub mod double_click_action;
pub mod error;
pub mod event_names;
pub mod geometry;
pub mod hit_test;
pub mod main_thread;
pub mod measurement_log;
pub mod menu_placement;
pub mod platform_window_chrome;
pub mod system_menu;
pub mod windows_version;

#[cfg(target_os = "linux")]
pub mod linux;
#[cfg(target_os = "windows")]
pub mod windows;

use platform_window_chrome::PlatformWindowChrome;

#[cfg(target_os = "linux")]
pub fn current_platform_chrome() -> Box<dyn PlatformWindowChrome> {
    Box::new(linux::LinuxWindowChrome::new())
}

#[cfg(target_os = "windows")]
pub fn current_platform_chrome() -> Box<dyn PlatformWindowChrome> {
    Box::new(windows::WindowsWindowChrome::new())
}
