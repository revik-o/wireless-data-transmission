use fluent_langneg::{LanguageIdentifier, NegotiationStrategy, negotiate_languages};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum DisplayLanguage {
    English,
    Russian,
    Ukrainian,
}

impl DisplayLanguage {
    pub const ALL: [Self; 3] = [Self::English, Self::Russian, Self::Ukrainian];

    pub fn code(self) -> &'static str {
        match self {
            Self::English => "en",
            Self::Russian => "ru",
            Self::Ukrainian => "uk",
        }
    }

    pub fn negotiate_from_system(system_locales: &[String]) -> Self {
        let requested: Vec<LanguageIdentifier> = system_locales
            .iter()
            .filter_map(|locale| locale.parse::<LanguageIdentifier>().ok())
            .collect();
        let available: Vec<LanguageIdentifier> = Self::ALL
            .iter()
            .filter_map(|language| language.code().parse::<LanguageIdentifier>().ok())
            .collect();
        let negotiated = negotiate_languages(&requested, &available, None, NegotiationStrategy::Lookup);
        Self::ALL
            .into_iter()
            .find(|language| {
                negotiated
                    .first()
                    .is_some_and(|negotiated_language| negotiated_language.language.as_str() == language.code())
            })
            .unwrap_or(Self::English)
    }
}

#[cfg(test)]
mod tests {
    use super::DisplayLanguage;

    fn negotiate(locales: &[&str]) -> DisplayLanguage {
        let owned: Vec<String> = locales.iter().map(|locale| (*locale).to_owned()).collect();
        DisplayLanguage::negotiate_from_system(&owned)
    }

    #[test]
    fn codes_are_the_values_of_the_language_query_parameter() {
        assert_eq!(DisplayLanguage::English.code(), "en");
        assert_eq!(DisplayLanguage::Russian.code(), "ru");
        assert_eq!(DisplayLanguage::Ukrainian.code(), "uk");
    }

    #[test]
    fn a_regional_russian_locale_negotiates_to_russian() {
        assert_eq!(negotiate(&["ru-RU"]), DisplayLanguage::Russian);
    }

    #[test]
    fn the_first_supported_locale_wins() {
        assert_eq!(negotiate(&["de-DE", "uk-UA", "ru"]), DisplayLanguage::Ukrainian);
    }

    #[test]
    fn unsupported_or_unparseable_locales_fall_back_to_english() {
        assert_eq!(negotiate(&["fr-FR", "not a locale"]), DisplayLanguage::English);
        assert_eq!(negotiate(&[]), DisplayLanguage::English);
    }
}
