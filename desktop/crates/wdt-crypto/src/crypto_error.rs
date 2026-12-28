#[derive(Debug, thiserror::Error)]
pub enum CryptoError {
    #[error("public key is not canonical")]
    NonCanonicalKey,
    #[error("public key has low order")]
    LowOrderKey,
    #[error("handshake message length or payload is invalid")]
    HandshakeMessageLength,
    #[error("handshake message failed to decrypt")]
    HandshakeDecryptionFailed,
    #[error("handshake already failed, finished or is not complete")]
    HandshakeOutOfOrder,
    #[error("transport nonce space is exhausted")]
    NonceExhausted,
    #[error("transport frame failed to decrypt")]
    TransportDecryptionFailed,
    #[error("transport cipher refuses every call after a failed decryption")]
    TransportCipherDisabled,
    #[error("plaintext is empty or longer than the record limit")]
    PlaintextLength,
    #[error("private key is all zero")]
    ZeroPrivateKey,
    #[error("key derivation failed")]
    KeyDerivationFailed,
    #[error("the random generator of the operating system failed")]
    RandomGeneratorFailed,
    #[error("the revealed value does not match the commitment")]
    SasCommitmentMismatch,
    #[error("noise protocol failure: {0}")]
    Noise(#[from] snow::Error),
}

impl CryptoError {
    pub fn failure_kind(&self) -> Option<&'static str> {
        match self {
            Self::NonCanonicalKey => Some("nonCanonicalKey"),
            Self::LowOrderKey => Some("lowOrderKey"),
            Self::HandshakeMessageLength => Some("handshakeMessageLength"),
            Self::HandshakeDecryptionFailed => Some("handshakeDecryptionFailed"),
            Self::NonceExhausted => Some("nonceExhausted"),
            _ => None,
        }
    }
}
