use serde::{Deserialize, Serialize};

use crate::DisplayLanguage;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum LanguagePreference {
    #[default]
    System,
    English,
    Russian,
    Ukrainian,
}

impl LanguagePreference {
    pub fn effective_language(self, system_locales: impl FnOnce() -> Vec<String>) -> DisplayLanguage {
        match self {
            Self::System => DisplayLanguage::negotiate_from_system(&system_locales()),
            Self::English => DisplayLanguage::English,
            Self::Russian => DisplayLanguage::Russian,
            Self::Ukrainian => DisplayLanguage::Ukrainian,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::LanguagePreference;
    use crate::DisplayLanguage;

    #[test]
    fn an_explicit_language_ignores_the_system_locales() {
        let language = LanguagePreference::Ukrainian.effective_language(|| vec!["ru-RU".to_owned()]);

        assert_eq!(language, DisplayLanguage::Ukrainian);
    }

    #[test]
    fn the_system_preference_follows_the_system_locales() {
        let language = LanguagePreference::System.effective_language(|| vec!["ru-RU".to_owned()]);

        assert_eq!(language, DisplayLanguage::Russian);
    }

    #[test]
    fn an_explicit_language_never_reads_the_system_locales() {
        let language = LanguagePreference::English.effective_language(|| unreachable!("system locales were read"));

        assert_eq!(language, DisplayLanguage::English);
    }
}
