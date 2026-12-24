use serde::{Deserialize, Serialize};

use crate::{ProtocolError, ProtocolLimits, Utf8BoundedText};

#[derive(Clone, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(transparent)]
pub struct SavedRelativePath(Utf8BoundedText<1, { ProtocolLimits::MAXIMUM_PATH_BYTES }>);

impl SavedRelativePath {
    pub fn new(text: String) -> Result<Self, ProtocolError> {
        Utf8BoundedText::new(text).map(Self)
    }

    pub fn text_for_display(&self) -> &str {
        self.0.as_text()
    }
}

#[cfg(test)]
mod tests {
    use super::SavedRelativePath;

    #[test]
    fn holds_one_to_4096_bytes_and_hands_them_out_for_display() {
        assert!(SavedRelativePath::new(String::new()).is_err());
        assert!(SavedRelativePath::new("a".repeat(4_097)).is_err());
        assert!(SavedRelativePath::new("a".repeat(4_096)).is_ok());
        assert_eq!(
            SavedRelativePath::new("a/b".to_owned()).unwrap().text_for_display(),
            "a/b"
        );
    }
}
