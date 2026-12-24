use std::fmt::{self, Debug, Formatter};

use serde::{Deserialize, Serialize};

use crate::{ProtocolError, ProtocolLimits};

#[derive(Clone, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(try_from = "String")]
pub struct ContactPhotoBase64(String);

impl ContactPhotoBase64 {
    pub fn new(text: String) -> Result<Self, ProtocolError> {
        let padding = text.bytes().rev().take_while(|byte| *byte == b'=').count();
        let body = &text[..text.len() - padding];
        let is_base64_body = body
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || byte == b'+' || byte == b'/');
        let is_padded_group_count = text.len().is_multiple_of(4) && padding <= 2;
        ProtocolError::invalid_unless(
            (4..=ProtocolLimits::MAXIMUM_CONTACT_PHOTO_BASE64_CHARACTERS).contains(&text.len())
                && is_base64_body
                && is_padded_group_count,
            "contact photo is not padded base64 within its limit",
        )?;
        Ok(Self(text))
    }

    pub fn as_text(&self) -> &str {
        &self.0
    }
}

impl TryFrom<String> for ContactPhotoBase64 {
    type Error = ProtocolError;

    fn try_from(text: String) -> Result<Self, Self::Error> {
        Self::new(text)
    }
}

impl Debug for ContactPhotoBase64 {
    fn fmt(&self, formatter: &mut Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("ContactPhotoBase64")
            .field("length", &self.0.len())
            .finish_non_exhaustive()
    }
}

#[cfg(test)]
mod tests {
    use super::ContactPhotoBase64;

    #[test]
    fn accepts_padded_base64_up_to_the_limit() {
        assert!(ContactPhotoBase64::new("/9j/".to_owned()).is_ok());
        assert!(ContactPhotoBase64::new("/9j=".to_owned()).is_ok());
        assert!(ContactPhotoBase64::new("A".repeat(43_692)).is_ok());
    }

    #[test]
    fn rejects_unpadded_oversized_empty_and_misplaced_padding() {
        assert!(ContactPhotoBase64::new("/9j".to_owned()).is_err());
        assert!(ContactPhotoBase64::new("A".repeat(43_696)).is_err());
        assert!(ContactPhotoBase64::new(String::new()).is_err());
        assert!(ContactPhotoBase64::new("/=j/".to_owned()).is_err());
    }
}
