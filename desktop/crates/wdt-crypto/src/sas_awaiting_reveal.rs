use crate::noise_handshake_parameters::KEY_LENGTH;
use crate::{CryptoError, SasCode, SasCommitmentValue, SasNonceValue};

#[derive(bon::Builder)]
#[builder(start_fn(vis = "pub(crate)"))]
pub struct SasAwaitingReveal {
    handshake_hash: [u8; KEY_LENGTH],
    commitment: SasCommitmentValue,
    initiator_nonce: SasNonceValue,
}

impl SasAwaitingReveal {
    pub fn initiator_nonce(&self) -> &SasNonceValue {
        &self.initiator_nonce
    }

    pub fn check_reveal(self, responder_nonce: &SasNonceValue) -> Result<SasCode, CryptoError> {
        if SasCommitmentValue::to(&self.handshake_hash, responder_nonce) != self.commitment {
            return Err(CryptoError::SasCommitmentMismatch);
        }
        SasCode::derive(&self.handshake_hash, responder_nonce, &self.initiator_nonce)
    }
}
