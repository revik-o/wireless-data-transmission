use std::fmt::{self, Debug, Formatter};

use serde::{Deserialize, Serialize};

use crate::{ProtocolError, ProtocolLimits};

#[derive(Clone, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(try_from = "String")]
pub struct PathComponent(String);

impl PathComponent {
    pub fn new(text: String) -> Result<Self, ProtocolError> {
        let has_forbidden_character = text.contains(['/', '\0']);
        ProtocolError::invalid_unless(
            (1..=ProtocolLimits::MAXIMUM_PATH_COMPONENT_BYTES).contains(&text.len())
                && !has_forbidden_character
                && text != "."
                && text != "..",
            "path component breaks the schema rule",
        )?;
        Ok(Self(text))
    }

    pub fn as_text(&self) -> &str {
        &self.0
    }
}

impl TryFrom<String> for PathComponent {
    type Error = ProtocolError;

    fn try_from(text: String) -> Result<Self, Self::Error> {
        Self::new(text)
    }
}

impl Debug for PathComponent {
    fn fmt(&self, formatter: &mut Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("PathComponent")
            .field("length", &self.0.len())
            .finish_non_exhaustive()
    }
}

#[cfg(test)]
mod tests {
    use super::PathComponent;

    #[test]
    fn rejects_separators_nul_dot_names_and_empty_or_oversized_text() {
        for text in ["a/b", "a\0b", ".", "..", ""] {
            assert!(PathComponent::new(text.to_owned()).is_err(), "{text:?}");
        }
        assert!(PathComponent::new("a".repeat(256)).is_err());
    }

    #[test]
    fn accepts_a_name_of_two_hundred_fifty_five_bytes() {
        assert!(PathComponent::new("a".repeat(255)).is_ok());
    }
}
