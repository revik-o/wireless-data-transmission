use tauri::{AppHandle, WebviewWindow};

use crate::button_layout_source::ResolvedButtonLayout;
use crate::double_click_action::DoubleClickAction;
use crate::error::WindowChromeError;
use crate::geometry::Rectangle;
use crate::menu_placement::MenuPlacement;

pub trait PlatformWindowChrome: Send + Sync {
    fn install(
        &self,
        window: &WebviewWindow,
        application: AppHandle,
    ) -> Result<(), WindowChromeError>;
    fn show_window_menu(
        &self,
        window: &WebviewWindow,
        placement: MenuPlacement,
    ) -> Result<bool, WindowChromeError>;
    fn report_maximize_button(
        &self,
        window: &WebviewWindow,
        rectangle: Option<Rectangle>,
    ) -> Result<(), WindowChromeError>;
    fn read_button_layout(&self) -> ResolvedButtonLayout;
    fn read_double_click_action(&self) -> DoubleClickAction;
}
