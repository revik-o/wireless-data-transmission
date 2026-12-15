use serde::{Deserialize, Serialize};

use crate::{LanguagePreference, WindowGeometry};

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", default)]
pub struct ApplicationSettings {
    pub language: LanguagePreference,
    pub window: WindowGeometry,
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::ApplicationSettings;
    use crate::LanguagePreference;

    #[test]
    fn an_empty_object_gives_the_defaults() {
        let settings: ApplicationSettings = serde_json::from_value(json!({})).unwrap();

        assert_eq!(settings, ApplicationSettings::default());
        assert_eq!(settings.language, LanguagePreference::System);
    }

    #[test]
    fn the_language_is_written_in_camel_case() {
        let settings = ApplicationSettings {
            language: LanguagePreference::Russian,
            ..ApplicationSettings::default()
        };

        let encoded = serde_json::to_value(settings).unwrap();

        assert_eq!(encoded["language"], json!("russian"));
    }
}
