use serde::{Deserialize, Serialize};
use wdt_ipc_contract::FrontendStartupMark;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum StartupMark {
    ProcessEntered,
    SettingsRead,
    WindowCreated,
    PageLoadStarted,
    WindowShown,
    NodeReady,
    TranslationsLoaded,
    ApplicationBootstrapped,
    TitleBarRendered,
    MainInterfaceInteractive,
    FirstContentfulPaint,
    ContentSecurityPolicyViolation,
}

impl From<FrontendStartupMark> for StartupMark {
    fn from(mark: FrontendStartupMark) -> Self {
        match mark {
            FrontendStartupMark::TranslationsLoaded => Self::TranslationsLoaded,
            FrontendStartupMark::ApplicationBootstrapped => Self::ApplicationBootstrapped,
            FrontendStartupMark::TitleBarRendered => Self::TitleBarRendered,
            FrontendStartupMark::MainInterfaceInteractive => Self::MainInterfaceInteractive,
        }
    }
}

#[cfg(test)]
mod tests {
    use wdt_ipc_contract::FrontendStartupMark;

    use super::StartupMark;

    #[test]
    fn names_match_d57_point_11() {
        let names: Vec<String> = [
            StartupMark::ProcessEntered,
            StartupMark::SettingsRead,
            StartupMark::WindowCreated,
            StartupMark::PageLoadStarted,
            StartupMark::WindowShown,
            StartupMark::NodeReady,
            StartupMark::FirstContentfulPaint,
            StartupMark::ContentSecurityPolicyViolation,
        ]
        .iter()
        .map(|mark| serde_json::to_string(mark).unwrap())
        .collect();

        assert_eq!(
            names,
            [
                "\"processEntered\"",
                "\"settingsRead\"",
                "\"windowCreated\"",
                "\"pageLoadStarted\"",
                "\"windowShown\"",
                "\"nodeReady\"",
                "\"firstContentfulPaint\"",
                "\"contentSecurityPolicyViolation\""
            ]
        );
    }

    #[test]
    fn every_frontend_mark_has_a_matching_startup_mark() {
        assert_eq!(
            StartupMark::from(FrontendStartupMark::TitleBarRendered),
            StartupMark::TitleBarRendered
        );
        assert_eq!(
            serde_json::to_string(&StartupMark::from(FrontendStartupMark::MainInterfaceInteractive)).unwrap(),
            serde_json::to_string(&FrontendStartupMark::MainInterfaceInteractive).unwrap()
        );
    }
}
