use std::fmt;
use std::hash::{Hash, Hasher};
use std::hint::black_box;

use serde::{Deserialize, Serialize};

use crate::ProtocolError;

const TOKEN_CHARACTERS: usize = 26;
const ZERO_PADDING_FINAL_CHARACTERS: &str = "AEIMQUY4";

#[derive(Clone, Serialize, Deserialize)]
#[serde(try_from = "String")]
pub struct PairingToken(String);

impl PartialEq for PairingToken {
    fn eq(&self, other: &Self) -> bool {
        let (own_bytes, other_bytes) = (self.0.as_bytes(), other.0.as_bytes());
        let difference = own_bytes
            .iter()
            .zip(other_bytes)
            .fold(0_u8, |difference, (own_byte, other_byte)| {
                black_box(difference | (own_byte ^ other_byte))
            });
        difference == 0 && own_bytes.len() == other_bytes.len()
    }
}

impl Eq for PairingToken {}

impl Hash for PairingToken {
    fn hash<State: Hasher>(&self, state: &mut State) {
        self.0.hash(state);
    }
}

impl fmt::Debug for PairingToken {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("PairingToken(redacted)")
    }
}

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
    fn compares_equal_only_for_the_same_text_and_never_prints_the_token() {
        let shown = PairingToken::new("JBSWY3DPEHPK3PXPJBSWY3DPEE".to_owned()).unwrap();
        let other = PairingToken::new("JBSWY3DPEHPK3PXPJBSWY3DPEA".to_owned()).unwrap();

        assert_eq!(shown, shown.clone());
        assert_ne!(shown, other);
        assert_eq!(format!("{shown:?}"), "PairingToken(redacted)");
        assert!(!format!("{:?}", Some(&shown)).contains("JBSWY"));
    }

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
