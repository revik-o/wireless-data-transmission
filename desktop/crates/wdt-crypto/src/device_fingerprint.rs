use sha2::{Digest, Sha256};

use crate::LowercaseHex;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub struct DeviceFingerprint([u8; 32]);

impl DeviceFingerprint {
    pub fn of_public_key(public_key: &[u8]) -> Self {
        Self(Sha256::digest(public_key).into())
    }

    pub fn as_bytes(&self) -> &[u8; 32] {
        &self.0
    }

    pub fn to_lowercase_hex(&self) -> String {
        LowercaseHex::encode(&self.0)
    }
}

#[cfg(test)]
mod tests {
    use super::DeviceFingerprint;

    #[test]
    fn writes_sixty_four_lowercase_hexadecimal_characters() {
        let fingerprint = DeviceFingerprint::of_public_key(&[7; 32]);
        let text = fingerprint.to_lowercase_hex();

        assert_eq!(text.len(), 64);
        assert!(text.chars().all(|character| matches!(character, '0'..='9' | 'a'..='f')));
    }

    #[test]
    fn hashes_the_public_key_with_sha_256() {
        let fingerprint = DeviceFingerprint::of_public_key(b"abc");

        assert_eq!(
            fingerprint.to_lowercase_hex(),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        );
    }
}
