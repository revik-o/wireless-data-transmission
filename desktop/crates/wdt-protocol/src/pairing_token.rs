use serde::{Deserialize, Serialize};

use crate::ProtocolError;

const TOKEN_CHARACTERS: usize = 26;
const ZERO_PADDING_FINAL_CHARACTERS: &str = "AEIMQUY4";

#[derive(Clone, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(try_from = "String")]
pub struct PairingToken(String);

impl PairingToken {
    pub fn new(text: String) -> Result<Self, ProtocolError> {
        let is_base32 = text
            .chars()
            .all(|character| character.is_ascii_uppercase() || ('2'..='7').contains(&character));
        let has_zero_padding_bits = text
            .chars()
            .last()
            .is_some_and(|character| ZERO_PADDING_FINAL_CHARACTERS.contains(character));
        ProtocolError::invalid_unless(
            text.len() == TOKEN_CHARACTERS && is_base32 && has_zero_padding_bits,
            "pairing token is not 26 canonical base32 characters",
        )?;
        Ok(Self(text))
    }

    pub fn as_text(&self) -> &str {
        &self.0
    }
}

impl TryFrom<String> for PairingToken {
    type Error = ProtocolError;

    fn try_from(text: String) -> Result<Self, Self::Error> {
        Self::new(text)
    }
}

#[cfg(test)]
mod tests {
    use super::PairingToken;

    #[test]
    fn accepts_a_token_whose_last_character_has_zero_padding_bits() {
        assert!(PairingToken::new("JBSWY3DPEHPK3PXPJBSWY3DPEE".to_owned()).is_ok());
    }

    #[test]
    fn rejects_a_token_with_a_padding_bit_set_a_wrong_length_or_alphabet() {
        assert!(PairingToken::new("JBSWY3DPEHPK3PXPJBSWY3DPEB".to_owned()).is_err());
        assert!(PairingToken::new("JBSWY3DPEHPK3PXPJBSWY3DPE".to_owned()).is_err());
        assert!(PairingToken::new("jbswy3dpehpk3pxpjbswy3dpee".to_owned()).is_err());
        assert!(PairingToken::new("1BSWY3DPEHPK3PXPJBSWY3DPEE".to_owned()).is_err());
    }
}
