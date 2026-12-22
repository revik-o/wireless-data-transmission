use serde::{Deserialize, Serialize};

use crate::ProtocolError;

const DIGEST_CHARACTERS: usize = 64;

#[derive(Clone, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(try_from = "String")]
pub struct LowercaseHexDigest(String);

impl LowercaseHexDigest {
    pub fn new(text: String) -> Result<Self, ProtocolError> {
        let is_lowercase_hex = text
            .chars()
            .all(|character| character.is_ascii_digit() || ('a'..='f').contains(&character));
        ProtocolError::invalid_unless(
            text.len() == DIGEST_CHARACTERS && is_lowercase_hex,
            "digest is not 64 lowercase hex characters",
        )?;
        Ok(Self(text))
    }

    pub fn as_text(&self) -> &str {
        &self.0
    }
}

impl TryFrom<String> for LowercaseHexDigest {
    type Error = ProtocolError;

    fn try_from(text: String) -> Result<Self, Self::Error> {
        Self::new(text)
    }
}

#[cfg(test)]
mod tests {
    use super::LowercaseHexDigest;

    #[test]
    fn accepts_sixty_four_lowercase_hex_characters() {
        assert!(LowercaseHexDigest::new("a".repeat(64)).is_ok());
    }

    #[test]
    fn rejects_uppercase_short_and_non_hex_text() {
        assert!(LowercaseHexDigest::new("A".repeat(64)).is_err());
        assert!(LowercaseHexDigest::new("a".repeat(63)).is_err());
        assert!(LowercaseHexDigest::new("g".repeat(64)).is_err());
    }
}
