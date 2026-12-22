use serde::{Deserialize, Serialize};

use crate::ProtocolError;

const GROUP_LENGTHS: [usize; 5] = [8, 4, 4, 4, 12];

#[derive(Clone, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(try_from = "String")]
pub struct UuidIdentifier(String);

impl UuidIdentifier {
    pub fn new(text: String) -> Result<Self, ProtocolError> {
        let groups: Vec<&str> = text.split('-').collect();
        let has_group_lengths = groups.len() == GROUP_LENGTHS.len()
            && groups
                .iter()
                .zip(GROUP_LENGTHS)
                .all(|(group, length)| group.len() == length);
        let is_lowercase_hex = text
            .chars()
            .all(|character| character == '-' || character.is_ascii_digit() || ('a'..='f').contains(&character));
        let is_version_four = text.as_bytes().get(14) == Some(&b'4');
        let has_variant = matches!(text.as_bytes().get(19), Some(b'8' | b'9' | b'a' | b'b'));
        ProtocolError::invalid_unless(
            has_group_lengths && is_lowercase_hex && is_version_four && has_variant,
            "identifier is not a lowercase UUID version 4",
        )?;
        Ok(Self(text))
    }

    pub fn as_text(&self) -> &str {
        &self.0
    }
}

impl TryFrom<String> for UuidIdentifier {
    type Error = ProtocolError;

    fn try_from(text: String) -> Result<Self, Self::Error> {
        Self::new(text)
    }
}

#[cfg(test)]
mod tests {
    use super::UuidIdentifier;

    const VALID: &str = "6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b";

    #[test]
    fn accepts_a_lowercase_version_four_identifier() {
        assert!(UuidIdentifier::new(VALID.to_owned()).is_ok());
    }

    #[test]
    fn rejects_uppercase_other_versions_and_other_variants() {
        assert!(UuidIdentifier::new(VALID.to_uppercase()).is_err());
        assert!(UuidIdentifier::new(VALID.replace("-4e8f", "-1e8f")).is_err());
        assert!(UuidIdentifier::new(VALID.replace("-9a0b", "-ca0b")).is_err());
    }

    #[test]
    fn rejects_text_with_misplaced_hyphens() {
        assert!(UuidIdentifier::new("6f1c2a9e5b7d-4e8f-9a0b-1c2d3e4f5a6b-".to_owned()).is_err());
    }
}
