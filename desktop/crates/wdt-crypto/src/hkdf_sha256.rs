use hkdf::Hkdf;
use sha2::Sha256;

use crate::CryptoError;

pub struct HkdfSha256;

impl HkdfSha256 {
    pub fn derive(
        input_key_material: &[u8],
        salt: &[u8],
        context_label: &[u8],
        output_length: usize,
    ) -> Result<Vec<u8>, CryptoError> {
        let mut output = vec![0_u8; output_length];
        Hkdf::<Sha256>::new(Some(salt), input_key_material)
            .expand(context_label, &mut output)
            .map_err(|_| CryptoError::KeyDerivationFailed)?;
        Ok(output)
    }
}

#[cfg(test)]
mod tests {
    use super::HkdfSha256;

    #[test]
    fn refuses_an_output_longer_than_255_hash_lengths() {
        assert!(HkdfSha256::derive(&[1; 32], &[0; 32], b"context_label", 255 * 32 + 1).is_err());
    }
}
