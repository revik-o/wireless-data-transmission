use crate::noise_handshake_parameters::KEY_LENGTH;
use crate::{NoiseRole, SasExchangeSeed, TransportCipher};

#[derive(bon::Builder)]
#[builder(start_fn(vis = "pub(crate)"))]
pub struct NoiseSession {
    role: NoiseRole,
    handshake_hash: [u8; KEY_LENGTH],
    remote_static_public_key: [u8; KEY_LENGTH],
    send_cipher: TransportCipher,
    receive_cipher: TransportCipher,
}

impl NoiseSession {
    #[cfg(test)]
    pub(crate) fn handshake_hash(&self) -> &[u8; KEY_LENGTH] {
        &self.handshake_hash
    }

    pub fn remote_static_public_key(&self) -> &[u8; KEY_LENGTH] {
        &self.remote_static_public_key
    }

    pub fn sas_exchange_seed(&self) -> SasExchangeSeed {
        SasExchangeSeed::new(self.handshake_hash, self.role)
    }

    pub fn into_ciphers(self) -> (TransportCipher, TransportCipher) {
        (self.send_cipher, self.receive_cipher)
    }
}
