use snow::Error;
use snow::types::Cipher;

use crate::noise_handshake_parameters::KEY_LENGTH;

pub struct WipingCipher {
    inner: Box<dyn Cipher>,
}

impl WipingCipher {
    pub fn wrapping(inner: Box<dyn Cipher>) -> Self {
        Self { inner }
    }
}

impl Cipher for WipingCipher {
    fn name(&self) -> &'static str {
        self.inner.name()
    }

    fn set(&mut self, key: &[u8; KEY_LENGTH]) {
        self.inner.set(key);
    }

    fn encrypt(&self, nonce: u64, authtext: &[u8], plaintext: &[u8], out: &mut [u8]) -> usize {
        self.inner.encrypt(nonce, authtext, plaintext, out)
    }

    fn decrypt(&self, nonce: u64, authtext: &[u8], ciphertext: &[u8], out: &mut [u8]) -> Result<usize, Error> {
        self.inner.decrypt(nonce, authtext, ciphertext, out)
    }

    fn rekey(&mut self) {
        self.inner.rekey();
    }
}

impl Drop for WipingCipher {
    fn drop(&mut self) {
        self.inner.set(&[0; KEY_LENGTH]);
    }
}
