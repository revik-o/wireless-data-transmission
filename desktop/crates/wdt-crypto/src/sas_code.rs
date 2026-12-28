use zeroize::Zeroizing;

use crate::noise_handshake_parameters::KEY_LENGTH;
use crate::{CryptoError, HkdfSha256, SasNonceValue};

const SALT: [u8; 32] = [0; 32];
pub(crate) const SAS_CONTEXT_LABEL: &[u8; 10] = b"WDT SAS v2";
const OUTPUT_LENGTH: usize = 8;
const MODULUS: u32 = 1_000_000;

#[derive(Clone, Copy, PartialEq, Eq)]
pub struct SasCode {
    number: u32,
}

impl SasCode {
    pub(crate) fn derive(
        handshake_hash: &[u8; KEY_LENGTH],
        responder_nonce: &SasNonceValue,
        initiator_nonce: &SasNonceValue,
    ) -> Result<Self, CryptoError> {
        let input_key_material = Zeroizing::new(
            [
                handshake_hash.as_slice(),
                responder_nonce.as_bytes(),
                initiator_nonce.as_bytes(),
            ]
            .concat(),
        );
        let sas_bytes = Zeroizing::new(HkdfSha256::derive(
            &input_key_material,
            &SALT,
            SAS_CONTEXT_LABEL,
            OUTPUT_LENGTH,
        )?);
        let leading_bytes: [u8; 4] = sas_bytes[..4]
            .try_into()
            .map_err(|_| CryptoError::KeyDerivationFailed)?;
        Ok(Self {
            number: u32::from_be_bytes(leading_bytes) % MODULUS,
        })
    }

    pub fn number(&self) -> u32 {
        self.number
    }

    pub fn digits(&self) -> String {
        format!("{:06}", self.number)
    }

    pub fn display_with_space(&self) -> String {
        let digits = self.digits();
        format!("{} {}", &digits[..3], &digits[3..])
    }

    pub fn display_with_hyphen(&self) -> String {
        let digits = self.digits();
        format!("{}-{}", &digits[..3], &digits[3..])
    }
}

#[cfg(test)]
mod tests {
    use super::SasCode;

    #[test]
    fn pads_a_small_number_with_leading_zeros() {
        let code = SasCode { number: 482 };

        assert_eq!(code.digits(), "000482");
        assert_eq!(code.display_with_space(), "000 482");
        assert_eq!(code.display_with_hyphen(), "000-482");
    }
}
