use snow::resolvers::{CryptoResolver, DefaultResolver};
use snow::types::Random;

use crate::CryptoError;

pub(crate) struct SystemRandom;

impl SystemRandom {
    pub(crate) fn source() -> Result<Box<dyn Random>, CryptoError> {
        DefaultResolver.resolve_rng().ok_or(CryptoError::RandomGeneratorFailed)
    }
}
