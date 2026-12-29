use std::io;

use wdt_crypto::CryptoError;
use wdt_protocol::ErrorCode;

use crate::{HandshakeFailureKind, TransportFailure};

#[derive(Debug, thiserror::Error)]
pub enum SessionError {
    #[error("handshake failed: {}", .0.wire_name())]
    Handshake(HandshakeFailureKind),
    #[error("no common protocol version")]
    VersionUnsupported,
    #[error("the peer is busy")]
    PeerBusy,
    #[error("protocol violation")]
    ProtocolViolation,
    #[error("a write stalled")]
    WriteStall,
    #[error("this device could not encode what it wanted to send")]
    EncodingFailed,
    #[error("the peer ended the session with {0:?}")]
    RefusedByPeer(ErrorCode),
    #[error("this device ended the session with {0:?}")]
    RefusedLocally(ErrorCode),
    #[error("the session is already closed")]
    SessionClosed,
    #[error("this session has no code exchange to start")]
    NoCodeExchange,
    #[error("a connection without a known fingerprint may only pair")]
    UnverifiedPeerMayOnlyPair,
    #[error("address is not a local address")]
    AddressNotLocal,
    #[error("transport failure: {0}")]
    Io(#[from] io::Error),
    #[error("cryptographic failure: {0}")]
    Crypto(CryptoError),
}

impl SessionError {
    pub fn transport_failure(&self) -> TransportFailure {
        match self {
            Self::Handshake(HandshakeFailureKind::HandshakeDeadline) => TransportFailure::SilenceTimeout,
            Self::WriteStall => TransportFailure::WriteStall,
            Self::Io(error) => TransportFailure::from_error_kind(error.kind()),
            Self::Handshake(_) | Self::ProtocolViolation => TransportFailure::ProtocolViolation,
            _ => TransportFailure::Unexpected,
        }
    }

    pub fn is_closed_gracefully(&self) -> bool {
        matches!(
            self,
            Self::RefusedLocally(_) | Self::VersionUnsupported | Self::PeerBusy
        )
    }

    pub fn handshake_failure_kind(&self) -> Option<HandshakeFailureKind> {
        match self {
            Self::Handshake(kind) => Some(*kind),
            _ => None,
        }
    }
}

impl From<CryptoError> for SessionError {
    fn from(error: CryptoError) -> Self {
        if let Some(kind) = HandshakeFailureKind::from_crypto_error(&error) {
            return Self::Handshake(kind);
        }
        match error {
            CryptoError::TransportDecryptionFailed
            | CryptoError::NonceExhausted
            | CryptoError::TransportCipherDisabled => Self::ProtocolViolation,
            other => Self::Crypto(other),
        }
    }
}

#[cfg(test)]
mod tests {
    use wdt_crypto::CryptoError;

    use super::SessionError;
    use crate::{HandshakeFailureKind, TransportFailure};

    #[test]
    fn a_transport_decryption_failure_is_a_protocol_violation() {
        let error = SessionError::from(CryptoError::TransportDecryptionFailed);

        assert!(matches!(error, SessionError::ProtocolViolation));
        assert_eq!(error.transport_failure(), TransportFailure::ProtocolViolation);
    }

    #[test]
    fn a_missed_handshake_deadline_reports_the_silence_timeout_reason() {
        let error = SessionError::Handshake(HandshakeFailureKind::HandshakeDeadline);

        assert_eq!(error.transport_failure(), TransportFailure::SilenceTimeout);
        assert_eq!(
            error.handshake_failure_kind().map(HandshakeFailureKind::wire_name),
            Some("handshakeDeadline")
        );
    }

    #[test]
    fn only_refusals_and_preamble_refusals_close_gracefully() {
        assert!(SessionError::RefusedLocally(wdt_protocol::ErrorCode::UntrustedPeer).is_closed_gracefully());
        assert!(SessionError::VersionUnsupported.is_closed_gracefully());
        assert!(SessionError::PeerBusy.is_closed_gracefully());
        assert!(!SessionError::ProtocolViolation.is_closed_gracefully());
        assert!(!SessionError::Handshake(HandshakeFailureKind::PreambleInvalid).is_closed_gracefully());
    }

    #[test]
    fn a_key_check_failure_keeps_its_failure_kind() {
        let error = SessionError::from(CryptoError::LowOrderKey);

        assert_eq!(error.handshake_failure_kind(), Some(HandshakeFailureKind::LowOrderKey));
    }
}
