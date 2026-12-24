use std::fmt::{self, Debug, Formatter};

use serde::{Deserialize, Serialize};

use crate::ProtocolError;

#[derive(Clone, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(try_from = "String")]
pub struct CodePointBoundedText<const MINIMUM_CODE_POINTS: usize, const MAXIMUM_CODE_POINTS: usize>(String);

impl<const MINIMUM_CODE_POINTS: usize, const MAXIMUM_CODE_POINTS: usize>
    CodePointBoundedText<MINIMUM_CODE_POINTS, MAXIMUM_CODE_POINTS>
{
    pub fn new(text: String) -> Result<Self, ProtocolError> {
        ProtocolError::invalid_unless(
            (MINIMUM_CODE_POINTS..=MAXIMUM_CODE_POINTS).contains(&text.chars().count()),
            "text length in code points outside its limits",
        )?;
        Ok(Self(text))
    }

    pub fn as_text(&self) -> &str {
        &self.0
    }
}

impl<const MINIMUM_CODE_POINTS: usize, const MAXIMUM_CODE_POINTS: usize> TryFrom<String>
    for CodePointBoundedText<MINIMUM_CODE_POINTS, MAXIMUM_CODE_POINTS>
{
    type Error = ProtocolError;

    fn try_from(text: String) -> Result<Self, Self::Error> {
        Self::new(text)
    }
}

impl<const MINIMUM_CODE_POINTS: usize, const MAXIMUM_CODE_POINTS: usize> Debug
    for CodePointBoundedText<MINIMUM_CODE_POINTS, MAXIMUM_CODE_POINTS>
{
    fn fmt(&self, formatter: &mut Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("CodePointBoundedText")
            .field("length", &self.0.len())
            .finish_non_exhaustive()
    }
}

#[cfg(test)]
mod tests {
    use super::CodePointBoundedText;

    #[test]
    fn counts_code_points_and_not_bytes() {
        assert!(CodePointBoundedText::<1, 2>::new("éé".to_owned()).is_ok());
        assert!(CodePointBoundedText::<1, 2>::new("ééé".to_owned()).is_err());
    }
}
