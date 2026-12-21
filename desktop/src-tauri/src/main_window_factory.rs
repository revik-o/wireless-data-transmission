use tauri::webview::NewWindowResponse;
use tauri::{Manager, Runtime, WebviewUrl, WebviewWindow, WebviewWindowBuilder};

use crate::{
    CanvasColor, DisplayLanguage, MonitorBounds, NavigationPolicy, ProductName, VisibleWindowPosition, WindowGeometry,
};

pub struct MainWindowFactory;

impl MainWindowFactory {
    pub const LABEL: &'static str = "main";
    pub const TITLE: &'static str = ProductName::DISPLAY_NAME;
    pub const VISIBLE_AT_CREATION: bool = cfg!(target_os = "windows");

    pub fn start_path(language: DisplayLanguage) -> String {
        format!("index.html?language={}", language.code())
    }

    pub fn build<RuntimeKind: Runtime>(
        manager: &impl Manager<RuntimeKind>,
        geometry: &WindowGeometry,
        monitors: &[MonitorBounds],
        language: DisplayLanguage,
    ) -> tauri::Result<WebviewWindow<RuntimeKind>> {
        let start_path = Self::start_path(language);
        let navigation_policy = NavigationPolicy::for_application(manager.config());
        tracing::debug!(%start_path, "creating the main window");
        let builder = WebviewWindowBuilder::new(manager, Self::LABEL, WebviewUrl::App(start_path.into()))
            .title(Self::TITLE)
            .visible(Self::VISIBLE_AT_CREATION)
            .decorations(false)
            .shadow(true)
            .background_color(CanvasColor::as_tauri_color())
            .inner_size(
                f64::from(geometry.width_logical_pixels()),
                f64::from(geometry.height_logical_pixels()),
            )
            .maximized(geometry.is_maximized())
            .on_navigation(move |url| navigation_policy.allows(url))
            .on_new_window(|url, _features| {
                tracing::warn!(scheme = url.scheme(), "a request for a new window was denied");
                NewWindowResponse::Deny
            });
        let builder = match VisibleWindowPosition::of(geometry, monitors) {
            Some(position) => builder.position(
                f64::from(position.horizontal_logical_pixels),
                f64::from(position.vertical_logical_pixels),
            ),
            None => builder.center(),
        };
        let window = builder.build()?;
        tracing::debug!(url = %window.url()?, "the main window exists");
        Ok(window)
    }
}

#[cfg(test)]
mod tests {
    use tauri::Manager;
    use tauri::test::{mock_builder, mock_context, noop_assets};

    use super::MainWindowFactory;
    use crate::{DisplayLanguage, WindowGeometry};

    #[test]
    fn the_start_path_carries_the_language_in_the_query_string() {
        assert_eq!(
            MainWindowFactory::start_path(DisplayLanguage::Ukrainian),
            "index.html?language=uk"
        );
        assert_eq!(
            MainWindowFactory::start_path(DisplayLanguage::English),
            "index.html?language=en"
        );
    }

    #[test]
    fn the_window_is_created_undecorated_with_the_main_label() {
        let application = mock_builder().build(mock_context(noop_assets())).unwrap();

        let window =
            MainWindowFactory::build(&application, &WindowGeometry::default(), &[], DisplayLanguage::Russian).unwrap();

        assert_eq!(window.label(), "main");
        assert!(!window.is_decorated().unwrap());
        assert!(application.get_webview_window("main").is_some());
        assert!(window.url().unwrap().as_str().contains("language=ru"));
    }
    #[test]
    fn only_windows_creates_the_window_visible_so_that_linux_shows_no_frame_before_the_splash() {
        assert_eq!(MainWindowFactory::VISIBLE_AT_CREATION, cfg!(target_os = "windows"));
    }
}
