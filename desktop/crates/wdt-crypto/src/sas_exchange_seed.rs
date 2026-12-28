use snow::types::Random;

#[cfg(any(test, feature = "test-support"))]
use crate::fixed_random::FixedRandom;
use crate::noise_handshake_parameters::KEY_LENGTH;
use crate::system_random::SystemRandom;
use crate::{CryptoError, NoiseRole, SasExchangeStart, SasInitiator, SasResponder};

pub struct SasExchangeSeed {
    handshake_hash: [u8; KEY_LENGTH],
    role: NoiseRole,
}

impl SasExchangeSeed {
    pub(crate) fn new(handshake_hash: [u8; KEY_LENGTH], role: NoiseRole) -> Self {
        Self { handshake_hash, role }
    }

    pub fn start(&self) -> Result<SasExchangeStart, CryptoError> {
        self.start_with_random_source(SystemRandom::source()?)
    }

    pub(crate) fn start_with_random_source(
        &self,
        mut random_source: Box<dyn Random>,
    ) -> Result<SasExchangeStart, CryptoError> {
        match self.role {
            NoiseRole::Initiator => Ok(SasExchangeStart::Initiator(SasInitiator::new(
                self.handshake_hash,
                random_source,
            ))),
            NoiseRole::Responder => {
                let (exchange, commitment) = SasResponder::commit(self.handshake_hash, &mut *random_source)?;
                Ok(SasExchangeStart::Responder { exchange, commitment })
            }
        }
    }
}

#[cfg(any(test, feature = "test-support"))]
impl SasExchangeSeed {
    pub fn start_with_fixed_nonce(&self, nonce: [u8; KEY_LENGTH]) -> Result<SasExchangeStart, CryptoError> {
        self.start_with_random_source(Box::new(FixedRandom(nonce)))
    }
}
