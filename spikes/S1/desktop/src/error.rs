use thiserror::Error;

#[derive(Debug, Error)]
pub enum SpikeError {
    #[error("input or output failure: {0}")]
    InputOutput(#[from] std::io::Error),
    #[error("noise failure: {0}")]
    Noise(#[from] snow::Error),
    #[error("frame of {length} bytes exceeds the maximum of {maximum} bytes")]
    FrameTooLarge { length: usize, maximum: usize },
    #[error("expected {expected} but received {received_length} bytes that do not match")]
    UnexpectedMessage {
        expected: &'static str,
        received_length: usize,
    },
    #[error(
        "bulk message {message_index} has {received_length} bytes instead of {expected_length}"
    )]
    UnexpectedBulkMessageLength {
        message_index: usize,
        received_length: usize,
        expected_length: usize,
    },
    #[error("received {received_count} bulk messages instead of {expected_count}")]
    UnexpectedBulkMessageCount {
        received_count: usize,
        expected_count: usize,
    },
    #[error("digest returned by the responder does not match the digest of the data sent")]
    DigestMismatch,
    #[error("digest message has {received_length} bytes instead of 32")]
    UnexpectedDigestLength { received_length: usize },
    #[error("handshake message carried a payload of {length} bytes but payloads must be empty")]
    UnexpectedHandshakePayload { length: usize },
    #[error("the two sides finished the handshake with different handshake hashes")]
    HandshakeHashMismatch,
    #[error("the responder thread panicked")]
    ResponderThreadPanicked,
    #[error("invalid hexadecimal text")]
    InvalidHexadecimal,
}
