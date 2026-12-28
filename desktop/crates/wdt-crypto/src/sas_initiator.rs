use snow::types::Random;

use crate::noise_handshake_parameters::KEY_LENGTH;
use crate::{CryptoError, SasAwaitingReveal, SasCommitmentValue, SasNonceValue};

pub struct SasInitiator {
    handshake_hash: [u8; KEY_LENGTH],
    random_source: Box<dyn Random>,
}

impl SasInitiator {
    pub(crate) fn new(handshake_hash: [u8; KEY_LENGTH], random_source: Box<dyn Random>) -> Self {
        Self {
            handshake_hash,
            random_source,
        }
    }

    pub fn accept_commitment(mut self, commitment: SasCommitmentValue) -> Result<SasAwaitingReveal, CryptoError> {
        let initiator_nonce = SasNonceValue::draw(&mut *self.random_source)?;
        Ok(SasAwaitingReveal::builder()
            .handshake_hash(self.handshake_hash)
            .commitment(commitment)
            .initiator_nonce(initiator_nonce)
            .build())
    }
}
