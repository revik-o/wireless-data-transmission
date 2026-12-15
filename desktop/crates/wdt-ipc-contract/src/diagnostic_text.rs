use serde::{Deserialize, Deserializer, Serialize};
use specta::datatype::DataType;
use specta::{Type, Types};

#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
#[serde(transparent)]
pub struct DiagnosticText(String);

impl DiagnosticText {
    pub const MAXIMUM_BYTES: usize = 1_024;
    pub const REPLACEMENT: char = '\u{FFFD}';

    pub fn new(untrusted: &str) -> Self {
        let mut cleaned = String::with_capacity(untrusted.len().min(Self::MAXIMUM_BYTES));
        for character in untrusted.chars() {
            let replacement_width = if Self::is_unsafe(character) {
                Self::REPLACEMENT.len_utf8()
            } else {
                character.len_utf8()
            };
            if cleaned.len() + replacement_width > Self::MAXIMUM_BYTES {
                break;
            }
            cleaned.push(if Self::is_unsafe(character) {
                Self::REPLACEMENT
            } else {
                character
            });
        }
        Self(cleaned)
    }

    pub fn as_text(&self) -> &str {
        &self.0
    }

    fn is_unsafe(character: char) -> bool {
        character.is_control() || matches!(character, '\u{202A}'..='\u{202E}' | '\u{2066}'..='\u{2069}')
    }
}

impl<'de> Deserialize<'de> for DiagnosticText {
    fn deserialize<DeserializerKind: Deserializer<'de>>(
        deserializer: DeserializerKind,
    ) -> Result<Self, DeserializerKind::Error> {
        let untrusted = String::deserialize(deserializer)?;
        Ok(Self::new(&untrusted))
    }
}

impl Type for DiagnosticText {
    fn definition(types: &mut Types) -> DataType {
        String::definition(types)
    }
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::DiagnosticText;

    #[test]
    fn a_line_feed_and_a_carriage_return_become_replacement_characters() {
        let text = DiagnosticText::new("first\nsecond\rthird");

        assert_eq!(text.as_text(), "first\u{FFFD}second\u{FFFD}third");
    }

    #[test]
    fn a_nul_becomes_a_replacement_character() {
        let text = DiagnosticText::new("before\0after");

        assert_eq!(text.as_text(), "before\u{FFFD}after");
        assert!(!text.as_text().contains('\0'));
    }

    #[test]
    fn bidirectional_formatting_characters_become_replacement_characters() {
        let text = DiagnosticText::new("a\u{202E}b\u{2066}c\u{2069}d\u{202A}e");

        assert_eq!(text.as_text(), "a\u{FFFD}b\u{FFFD}c\u{FFFD}d\u{FFFD}e");
    }

    #[test]
    fn ordinary_text_including_cyrillic_is_kept() {
        let text = DiagnosticText::new("Помилка запуску: style-src-attr");

        assert_eq!(text.as_text(), "Помилка запуску: style-src-attr");
    }

    #[test]
    fn an_oversized_text_is_cut_at_the_maximum_number_of_bytes() {
        let text = DiagnosticText::new(&"a".repeat(5_000));

        assert_eq!(text.as_text().len(), DiagnosticText::MAXIMUM_BYTES);
    }

    #[test]
    fn a_multi_byte_character_across_the_limit_is_dropped_whole() {
        let untrusted = format!("{}{}", "a".repeat(DiagnosticText::MAXIMUM_BYTES - 1), "я");

        let text = DiagnosticText::new(&untrusted);

        assert_eq!(text.as_text(), "a".repeat(DiagnosticText::MAXIMUM_BYTES - 1));
    }

    #[test]
    fn replacement_characters_count_towards_the_limit() {
        let text = DiagnosticText::new(&"\n".repeat(2_000));

        assert!(text.as_text().len() <= DiagnosticText::MAXIMUM_BYTES);
        assert!(
            text.as_text()
                .chars()
                .all(|character| character == DiagnosticText::REPLACEMENT)
        );
    }

    #[test]
    fn deserializing_cleans_the_text_so_a_handler_never_sees_the_raw_string() {
        let text: DiagnosticText = serde_json::from_value(json!("line one\nline two\0")).unwrap();

        assert_eq!(text.as_text(), "line one\u{FFFD}line two\u{FFFD}");
    }

    #[test]
    fn serializing_gives_a_plain_json_string() {
        let text = DiagnosticText::new("plain");

        assert_eq!(serde_json::to_value(&text).unwrap(), json!("plain"));
    }
}
