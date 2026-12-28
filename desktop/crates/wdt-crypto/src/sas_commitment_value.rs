use sha2::{Digest, Sha256};

use crate::SasNonceValue;
use crate::noise_handshake_parameters::KEY_LENGTH;

pub(crate) const SAS_COMMITMENT_LABEL: &[u8; 21] = b"WDT SAS commitment v1";

#[derive(Clone, Copy, PartialEq, Eq)]
pub struct SasCommitmentValue([u8; KEY_LENGTH]);

impl SasCommitmentValue {
    pub fn from_bytes(bytes: [u8; KEY_LENGTH]) -> Self {
        Self(bytes)
    }

    pub fn as_bytes(&self) -> &[u8; KEY_LENGTH] {
        &self.0
    }

    pub(crate) fn to(handshake_hash: &[u8; KEY_LENGTH], responder_nonce: &SasNonceValue) -> Self {
        let digest = Sha256::new()
            .chain_update(SAS_COMMITMENT_LABEL)
            .chain_update(handshake_hash)
            .chain_update(responder_nonce.as_bytes())
            .finalize();
        Self(digest.into())
    }
}
