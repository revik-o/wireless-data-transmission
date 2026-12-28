use snow::types::Random;

use crate::noise_handshake_parameters::KEY_LENGTH;
use crate::{CryptoError, SasCode, SasCommitmentValue, SasNonceValue, SasOpening};

pub struct SasResponder {
    handshake_hash: [u8; KEY_LENGTH],
    responder_nonce: SasNonceValue,
}

impl SasResponder {
    pub(crate) fn commit(
        handshake_hash: [u8; KEY_LENGTH],
        random_source: &mut dyn Random,
    ) -> Result<(Self, SasCommitmentValue), CryptoError> {
        let responder_nonce = SasNonceValue::draw(random_source)?;
        let commitment = SasCommitmentValue::to(&handshake_hash, &responder_nonce);
        let responder = Self {
            handshake_hash,
            responder_nonce,
        };
        Ok((responder, commitment))
    }

    pub fn reveal(self, initiator_nonce: &SasNonceValue) -> Result<SasOpening, CryptoError> {
        let code = SasCode::derive(&self.handshake_hash, &self.responder_nonce, initiator_nonce)?;
        Ok(SasOpening {
            responder_nonce: self.responder_nonce,
            code,
        })
    }
}
