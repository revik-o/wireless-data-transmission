use std::fmt;

use snow::params::DHChoice;
use snow::resolvers::{CryptoResolver, DefaultResolver};
use zeroize::Zeroizing;

use crate::noise_handshake_parameters::KEY_LENGTH;
use crate::system_random::SystemRandom;
use crate::{CryptoError, DeviceFingerprint};

pub struct StaticKeyPair {
    private_key: Zeroizing<[u8; KEY_LENGTH]>,
    public_key: [u8; KEY_LENGTH],
}

impl StaticKeyPair {
    pub fn generate() -> Result<Self, CryptoError> {
        let mut random_source = SystemRandom::source()?;
        let mut private_key = Zeroizing::new([0_u8; KEY_LENGTH]);
        random_source
            .try_fill_bytes(private_key.as_mut_slice())
            .map_err(|_| CryptoError::RandomGeneratorFailed)?;
        Self::from_private_key(&private_key)
    }

    pub fn from_private_key(private_key: &[u8; KEY_LENGTH]) -> Result<Self, CryptoError> {
        if private_key == &[0; KEY_LENGTH] {
            return Err(CryptoError::ZeroPrivateKey);
        }
        let mut diffie_hellman = DefaultResolver
            .resolve_dh(&DHChoice::Curve25519)
            .ok_or(CryptoError::KeyDerivationFailed)?;
        diffie_hellman.set(private_key);
        let public_key: Result<[u8; KEY_LENGTH], _> = diffie_hellman.pubkey().try_into();
        diffie_hellman.set(&[0; KEY_LENGTH]);
        Ok(Self {
            private_key: Zeroizing::new(*private_key),
            public_key: public_key.map_err(|_| CryptoError::KeyDerivationFailed)?,
        })
    }

    pub fn public_key(&self) -> &[u8; KEY_LENGTH] {
        &self.public_key
    }

    pub fn fingerprint(&self) -> DeviceFingerprint {
        DeviceFingerprint::of_public_key(&self.public_key)
    }

    pub(crate) fn private_key_bytes(&self) -> &[u8; KEY_LENGTH] {
        &self.private_key
    }
}

impl fmt::Debug for StaticKeyPair {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_tuple("StaticKeyPair")
            .field(&self.fingerprint().to_lowercase_hex())
            .finish()
    }
}

#[cfg(test)]
mod tests {
    use super::StaticKeyPair;
    use crate::CryptoError;

    #[test]
    fn debug_output_shows_the_fingerprint_and_never_the_private_key() {
        let key_pair = StaticKeyPair::from_private_key(&[0x11; 32]).unwrap();
        let printed = format!("{key_pair:?}");

        assert!(printed.contains(&key_pair.fingerprint().to_lowercase_hex()));
        assert!(!printed.contains("1111"));
        assert!(!printed.contains("17, 17"));
    }

    #[test]
    fn refuses_an_all_zero_private_key() {
        let refused = StaticKeyPair::from_private_key(&[0; 32]);

        assert!(matches!(refused, Err(CryptoError::ZeroPrivateKey)));
    }

    #[test]
    fn generates_distinct_key_pairs() {
        let first = StaticKeyPair::generate().unwrap();
        let second = StaticKeyPair::generate().unwrap();

        assert_ne!(first.public_key(), second.public_key());
    }

    #[test]
    fn derives_the_rfc_7748_public_key() {
        let private_key: [u8; 32] = [
            0x77, 0x07, 0x6d, 0x0a, 0x73, 0x18, 0xa5, 0x7d, 0x3c, 0x16, 0xc1, 0x72, 0x51, 0xb2, 0x66, 0x45, 0xdf, 0x4c,
            0x2f, 0x87, 0xeb, 0xc0, 0x99, 0x2a, 0xb1, 0x77, 0xfb, 0xa5, 0x1d, 0xb9, 0x2c, 0x2a,
        ];
        let key_pair = StaticKeyPair::from_private_key(&private_key).unwrap();

        assert_eq!(key_pair.public_key()[..4], [0x85, 0x20, 0xf0, 0x09]);
    }
}
