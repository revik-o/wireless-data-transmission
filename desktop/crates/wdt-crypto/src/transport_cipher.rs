use snow::params::CipherChoice;
use snow::resolvers::{CryptoResolver, DefaultResolver};
use snow::types::Cipher;

use crate::CryptoError;
use crate::noise_handshake_parameters::KEY_LENGTH;
use crate::wiping_cipher::WipingCipher;

const TAG_LENGTH: usize = 16;
const MAXIMUM_PLAINTEXT_LENGTH: usize = 65_519;
const MAXIMUM_CIPHERTEXT_LENGTH: usize = 65_535;
const FORBIDDEN_COUNTER: u64 = u64::MAX;

pub struct TransportCipher {
    cipher: Box<dyn Cipher>,
    next_counter: u64,
    is_usable: bool,
}

impl TransportCipher {
    pub(crate) fn from_key(key: &[u8; KEY_LENGTH]) -> Result<Self, CryptoError> {
        let mut cipher = DefaultResolver
            .resolve_cipher(&CipherChoice::ChaChaPoly)
            .map(WipingCipher::wrapping)
            .ok_or(CryptoError::KeyDerivationFailed)?;
        cipher.set(key);
        Ok(Self {
            cipher: Box::new(cipher),
            next_counter: 0,
            is_usable: true,
        })
    }

    pub fn seal(&mut self, plaintext: &[u8]) -> Result<Vec<u8>, CryptoError> {
        if !(1..=MAXIMUM_PLAINTEXT_LENGTH).contains(&plaintext.len()) {
            return Err(CryptoError::PlaintextLength);
        }
        self.ensure_cipher_is_usable()?;
        let mut ciphertext = vec![0_u8; plaintext.len() + TAG_LENGTH];
        let written = self.cipher.encrypt(self.next_counter, &[], plaintext, &mut ciphertext);
        ciphertext.truncate(written);
        self.next_counter += 1;
        Ok(ciphertext)
    }

    pub fn open(&mut self, ciphertext: &[u8]) -> Result<Vec<u8>, CryptoError> {
        self.ensure_cipher_is_usable()?;
        if ciphertext.len() <= TAG_LENGTH || ciphertext.len() > MAXIMUM_CIPHERTEXT_LENGTH {
            return Err(self.disable_after_failed_open());
        }
        let mut plaintext = vec![0_u8; ciphertext.len() - TAG_LENGTH];
        let written = self
            .cipher
            .decrypt(self.next_counter, &[], ciphertext, &mut plaintext)
            .map_err(|_| self.disable_after_failed_open())?;
        plaintext.truncate(written);
        self.next_counter += 1;
        Ok(plaintext)
    }

    fn disable_after_failed_open(&mut self) -> CryptoError {
        self.is_usable = false;
        CryptoError::TransportDecryptionFailed
    }

    fn ensure_cipher_is_usable(&self) -> Result<(), CryptoError> {
        if !self.is_usable {
            return Err(CryptoError::TransportCipherDisabled);
        }
        if self.next_counter == FORBIDDEN_COUNTER {
            return Err(CryptoError::NonceExhausted);
        }
        Ok(())
    }

    #[cfg(test)]
    pub(crate) fn starting_at(mut self, counter: u64) -> Self {
        self.next_counter = counter;
        self
    }

    #[cfg(test)]
    pub(crate) fn next_counter(&self) -> u64 {
        self.next_counter
    }
}

#[cfg(test)]
mod tests {
    use super::TransportCipher;
    use crate::CryptoError;

    fn pair() -> (TransportCipher, TransportCipher) {
        (
            TransportCipher::from_key(&[9; 32]).unwrap(),
            TransportCipher::from_key(&[9; 32]).unwrap(),
        )
    }

    #[test]
    fn opens_what_the_other_side_sealed_in_order() {
        let (mut sender, mut receiver) = pair();

        for plaintext in [b"one".as_slice(), b"two", b"three"] {
            let frame = sender.seal(plaintext).unwrap();
            assert_eq!(receiver.open(&frame).unwrap(), plaintext);
        }
        assert_eq!(sender.next_counter(), 3);
        assert_eq!(receiver.next_counter(), 3);
    }

    #[test]
    fn a_frame_replayed_or_reordered_fails_to_decrypt() {
        let (mut sender, mut receiver) = pair();
        let first = sender.seal(b"first").unwrap();
        let second = sender.seal(b"second").unwrap();

        assert!(matches!(
            receiver.open(&second),
            Err(CryptoError::TransportDecryptionFailed)
        ));
        assert!(matches!(
            receiver.open(&first),
            Err(CryptoError::TransportCipherDisabled)
        ));
    }

    #[test]
    fn a_replayed_frame_fails_to_decrypt_after_its_first_opening() {
        let (mut sender, mut receiver) = pair();
        let first = sender.seal(b"first").unwrap();

        assert!(receiver.open(&first).is_ok());
        assert!(matches!(
            receiver.open(&first),
            Err(CryptoError::TransportDecryptionFailed)
        ));
    }

    #[test]
    fn refuses_every_call_after_a_failed_open() {
        let (mut sender, mut receiver) = pair();
        let mut forged = sender.seal(b"payload").unwrap();
        forged[0] ^= 1;
        let genuine = sender.seal(b"later").unwrap();

        assert!(receiver.open(&forged).is_err());
        assert!(matches!(
            receiver.open(&genuine),
            Err(CryptoError::TransportCipherDisabled)
        ));
        assert!(matches!(
            receiver.seal(b"reply"),
            Err(CryptoError::TransportCipherDisabled)
        ));
    }

    #[test]
    fn a_failed_decryption_does_not_advance_the_counter() {
        let (mut sender, mut receiver) = pair();
        let mut frame = sender.seal(b"payload").unwrap();
        frame[0] ^= 1;

        assert!(receiver.open(&frame).is_err());
        assert_eq!(receiver.next_counter(), 0);
    }

    #[test]
    fn refuses_a_frame_shorter_than_seventeen_bytes() {
        let (_, mut receiver) = pair();

        assert!(matches!(
            receiver.open(&[0; 16]),
            Err(CryptoError::TransportDecryptionFailed)
        ));
    }

    #[test]
    fn refuses_an_empty_plaintext_without_using_a_nonce() {
        let (mut sender, _) = pair();

        assert!(matches!(sender.seal(&[]), Err(CryptoError::PlaintextLength)));
        assert_eq!(sender.next_counter(), 0);
    }

    #[test]
    fn refuses_a_plaintext_over_the_record_limit_without_using_a_nonce() {
        let (mut sender, _) = pair();

        let too_long = vec![0_u8; 65_520];
        let longest = vec![0_u8; 65_519];

        assert!(matches!(sender.seal(&too_long), Err(CryptoError::PlaintextLength)));
        assert_eq!(sender.next_counter(), 0);
        assert!(sender.seal(&longest).is_ok());
    }

    #[test]
    fn the_last_usable_counter_is_two_to_the_sixty_four_minus_two() {
        let (sender, receiver) = pair();
        let mut sender = sender.starting_at(u64::MAX - 1);
        let mut receiver = receiver.starting_at(u64::MAX - 1);

        let frame = sender.seal(b"last").unwrap();
        assert_eq!(receiver.open(&frame).unwrap(), b"last");
        assert!(matches!(sender.seal(b"more"), Err(CryptoError::NonceExhausted)));
        assert!(matches!(receiver.open(&frame), Err(CryptoError::NonceExhausted)));
        assert_eq!(sender.next_counter(), u64::MAX);
    }
}
