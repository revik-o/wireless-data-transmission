use snow::types::Random;
use zeroize::Zeroizing;

use crate::CryptoError;
use crate::noise_handshake_parameters::KEY_LENGTH;

pub struct SasNonceValue(Zeroizing<[u8; KEY_LENGTH]>);

impl SasNonceValue {
    pub fn from_bytes(bytes: [u8; KEY_LENGTH]) -> Self {
        Self(Zeroizing::new(bytes))
    }

    pub fn as_bytes(&self) -> &[u8; KEY_LENGTH] {
        &self.0
    }

    pub(crate) fn draw(random_source: &mut dyn Random) -> Result<Self, CryptoError> {
        let mut bytes = Zeroizing::new([0_u8; KEY_LENGTH]);
        random_source
            .try_fill_bytes(bytes.as_mut_slice())
            .map_err(|_| CryptoError::RandomGeneratorFailed)?;
        Ok(Self(bytes))
    }
}
