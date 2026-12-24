use std::fmt::{self, Debug, Formatter};

use serde::{Deserialize, Serialize};

use crate::ProtocolError;

#[derive(Clone, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(try_from = "String")]
pub struct Utf8BoundedText<const MINIMUM_BYTES: usize, const MAXIMUM_BYTES: usize>(String);

impl<const MINIMUM_BYTES: usize, const MAXIMUM_BYTES: usize> Utf8BoundedText<MINIMUM_BYTES, MAXIMUM_BYTES> {
    pub fn new(text: String) -> Result<Self, ProtocolError> {
        ProtocolError::invalid_unless(
            (MINIMUM_BYTES..=MAXIMUM_BYTES).contains(&text.len()),
            "text length in UTF-8 bytes outside its limits",
        )?;
        Ok(Self(text))
    }

    pub fn as_text(&self) -> &str {
        &self.0
    }
}

impl<const MINIMUM_BYTES: usize, const MAXIMUM_BYTES: usize> TryFrom<String>
    for Utf8BoundedText<MINIMUM_BYTES, MAXIMUM_BYTES>
{
    type Error = ProtocolError;

    fn try_from(text: String) -> Result<Self, Self::Error> {
        Self::new(text)
    }
}

impl<const MINIMUM_BYTES: usize, const MAXIMUM_BYTES: usize> Debug for Utf8BoundedText<MINIMUM_BYTES, MAXIMUM_BYTES> {
    fn fmt(&self, formatter: &mut Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("Utf8BoundedText")
            .field("length", &self.0.len())
            .finish_non_exhaustive()
    }
}

#[cfg(test)]
mod tests {
    use super::Utf8BoundedText;

    #[test]
    fn counts_utf8_bytes_and_not_characters() {
        assert!(Utf8BoundedText::<1, 2>::new("é".to_owned()).is_ok());
        assert!(Utf8BoundedText::<1, 2>::new("éa".to_owned()).is_err());
    }

    #[test]
    fn rejects_text_shorter_than_the_minimum() {
        assert!(Utf8BoundedText::<1, 2>::new(String::new()).is_err());
    }
}
