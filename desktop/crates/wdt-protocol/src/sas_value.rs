use std::fmt::{self, Write};

use serde::{Deserialize, Serialize};

use crate::{LowercaseHexDigest, ProtocolError};

const VALUE_BYTES: usize = 32;

#[derive(Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(try_from = "String", into = "String")]
pub struct SasValue([u8; VALUE_BYTES]);

impl SasValue {
    pub fn from_bytes(bytes: [u8; VALUE_BYTES]) -> Self {
        Self(bytes)
    }

    pub fn as_bytes(&self) -> &[u8; VALUE_BYTES] {
        &self.0
    }
}

impl TryFrom<String> for SasValue {
    type Error = ProtocolError;

    fn try_from(text: String) -> Result<Self, Self::Error> {
        let digest = LowercaseHexDigest::new(text)?;
        let digit_value = |character: u8| {
            if character.is_ascii_digit() {
                character - b'0'
            } else {
                character - b'a' + 10
            }
        };
        let mut bytes = [0; VALUE_BYTES];
        for (byte, [high, low]) in bytes.iter_mut().zip(digest.as_text().as_bytes().as_chunks::<2>().0) {
            *byte = digit_value(*high) << 4 | digit_value(*low);
        }
        Ok(Self(bytes))
    }
}

impl From<SasValue> for String {
    fn from(value: SasValue) -> Self {
        value.0.iter().fold(String::new(), |mut text, byte| {
            let _ = write!(text, "{byte:02x}");
            text
        })
    }
}

impl fmt::Debug for SasValue {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("SasValue(redacted)")
    }
}

#[cfg(test)]
mod tests {
    use super::SasValue;

    #[test]
    fn writes_and_reads_every_byte_as_two_lowercase_hex_characters() {
        let mut bytes = [0; 32];
        bytes[..4].copy_from_slice(&[0x00, 0x09, 0xaf, 0xf0]);

        let text = String::from(SasValue::from_bytes(bytes));

        assert_eq!(text, format!("0009aff0{}", "0".repeat(56)));
        assert_eq!(SasValue::try_from(text).unwrap().as_bytes(), &bytes);
    }
}
