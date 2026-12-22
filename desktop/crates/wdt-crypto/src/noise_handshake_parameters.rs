use snow::params::NoiseParams;

use crate::CryptoError;

pub(crate) const KEY_LENGTH: usize = 32;

pub struct NoiseHandshakeParameters;

impl NoiseHandshakeParameters {
    pub const PROTOCOL_NAME: &'static str = "Noise_XX_25519_ChaChaPoly_SHA256";

    pub fn parse() -> Result<NoiseParams, CryptoError> {
        Ok(Self::PROTOCOL_NAME.parse()?)
    }
}

#[cfg(test)]
mod tests {
    use snow::params::HandshakePattern;

    use super::NoiseHandshakeParameters;

    #[test]
    fn parses_the_noise_xx_protocol_name() {
        let parameters = NoiseHandshakeParameters::parse().unwrap();

        assert_eq!(parameters.handshake.pattern, HandshakePattern::XX);
        assert_eq!(parameters.name, NoiseHandshakeParameters::PROTOCOL_NAME);
    }
}
