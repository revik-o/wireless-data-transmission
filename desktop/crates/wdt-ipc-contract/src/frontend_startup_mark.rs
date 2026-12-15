use serde::{Deserialize, Serialize};
use specta::Type;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize, Type)]
#[serde(rename_all = "camelCase")]
pub enum FrontendStartupMark {
    TranslationsLoaded,
    ApplicationBootstrapped,
    TitleBarRendered,
    MainInterfaceInteractive,
}

#[cfg(test)]
mod tests {
    use super::FrontendStartupMark;

    #[test]
    fn serializes_with_the_names_of_d57_point_11() {
        let names: Vec<String> = [
            FrontendStartupMark::TranslationsLoaded,
            FrontendStartupMark::ApplicationBootstrapped,
            FrontendStartupMark::TitleBarRendered,
            FrontendStartupMark::MainInterfaceInteractive,
        ]
        .iter()
        .map(|mark| serde_json::to_string(mark).unwrap())
        .collect();

        assert_eq!(
            names,
            [
                "\"translationsLoaded\"",
                "\"applicationBootstrapped\"",
                "\"titleBarRendered\"",
                "\"mainInterfaceInteractive\""
            ]
        );
    }
}
