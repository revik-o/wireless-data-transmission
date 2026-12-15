use std::io;

#[derive(Debug, thiserror::Error)]
pub enum DiscoveryError {
    #[error("socket operation failed: {0}")]
    Socket(#[from] io::Error),
    #[error("datagram is not a WDT-S2 message")]
    UnknownPrefix,
    #[error("beacon body is invalid: {0}")]
    InvalidBody(#[from] serde_json::Error),
    #[error("fingerprint must be 16 lowercase hexadecimal digits")]
    InvalidFingerprint,
    #[error("no usable IPv4 interface")]
    NoUsableInterface,
}
