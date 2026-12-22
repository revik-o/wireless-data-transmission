use std::io::ErrorKind;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum TransportFailure {
    SilenceTimeout,
    WriteStall,
    PeerClosed,
    ConnectionRefused,
    Unreachable,
    ConnectionReset,
    ProtocolViolation,
    Unexpected,
}

impl TransportFailure {
    pub fn wire_name(self) -> &'static str {
        match self {
            Self::SilenceTimeout => "silenceTimeout",
            Self::WriteStall => "writeStall",
            Self::PeerClosed => "peerClosed",
            Self::ConnectionRefused => "connectionRefused",
            Self::Unreachable => "unreachable",
            Self::ConnectionReset => "connectionReset",
            Self::ProtocolViolation => "protocolViolation",
            Self::Unexpected => "unexpected",
        }
    }

    pub fn from_error_kind(kind: ErrorKind) -> Self {
        match kind {
            ErrorKind::TimedOut => Self::SilenceTimeout,
            ErrorKind::UnexpectedEof => Self::PeerClosed,
            ErrorKind::ConnectionRefused => Self::ConnectionRefused,
            ErrorKind::HostUnreachable | ErrorKind::NetworkUnreachable => Self::Unreachable,
            ErrorKind::ConnectionReset | ErrorKind::ConnectionAborted | ErrorKind::BrokenPipe => Self::ConnectionReset,
            _ => Self::Unexpected,
        }
    }
}

#[cfg(test)]
mod tests {
    use std::io::ErrorKind;

    use super::TransportFailure;

    #[test]
    fn maps_io_error_kinds_to_the_shared_failure_names() {
        let named = |kind| TransportFailure::from_error_kind(kind).wire_name();

        assert_eq!(named(ErrorKind::UnexpectedEof), "peerClosed");
        assert_eq!(named(ErrorKind::ConnectionAborted), "connectionReset");
        assert_eq!(named(ErrorKind::NetworkUnreachable), "unreachable");
        assert_eq!(named(ErrorKind::PermissionDenied), "unexpected");
    }
}
