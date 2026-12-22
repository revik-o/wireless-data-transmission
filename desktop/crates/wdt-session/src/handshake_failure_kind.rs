use wdt_crypto::CryptoError;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum HandshakeFailureKind {
    PreambleInvalid,
    HandshakeMessageLength,
    HandshakeDeadline,
    NonCanonicalKey,
    LowOrderKey,
    HandshakeDecryptionFailed,
    HandshakePayloadInvalid,
    RemoteKeyMismatch,
}

impl HandshakeFailureKind {
    pub fn wire_name(self) -> &'static str {
        match self {
            Self::PreambleInvalid => "preambleInvalid",
            Self::HandshakeMessageLength => "handshakeMessageLength",
            Self::HandshakeDeadline => "handshakeDeadline",
            Self::NonCanonicalKey => "nonCanonicalKey",
            Self::LowOrderKey => "lowOrderKey",
            Self::HandshakeDecryptionFailed => "handshakeDecryptionFailed",
            Self::HandshakePayloadInvalid => "handshakePayloadInvalid",
            Self::RemoteKeyMismatch => "remoteKeyMismatch",
        }
    }

    pub(crate) fn from_crypto_error(error: &CryptoError) -> Option<Self> {
        match error {
            CryptoError::NonCanonicalKey => Some(Self::NonCanonicalKey),
            CryptoError::LowOrderKey => Some(Self::LowOrderKey),
            CryptoError::HandshakeMessageLength => Some(Self::HandshakeMessageLength),
            CryptoError::HandshakeDecryptionFailed => Some(Self::HandshakeDecryptionFailed),
            _ => None,
        }
    }
}
