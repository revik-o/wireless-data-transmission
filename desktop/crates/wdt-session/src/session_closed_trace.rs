use wdt_protocol::ErrorCode;

use crate::{ConnectionIntent, HandshakeFailureKind, SessionCloseReason, SessionError, StreamIndex};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct SessionClosedTrace {
    pub stream_index: u64,
    pub reason: SessionCloseReason,
    pub failure_kind: Option<HandshakeFailureKind>,
    pub error_code: Option<ErrorCode>,
}

impl SessionClosedTrace {
    pub fn of_failed_connection(error: &SessionError, intent: Option<&ConnectionIntent>) -> Self {
        let error_code = match error {
            SessionError::RefusedLocally(code) | SessionError::RefusedByPeer(code) => Some(*code),
            SessionError::VersionUnsupported => Some(ErrorCode::VersionUnsupported),
            SessionError::PeerBusy => Some(ErrorCode::Busy),
            _ => None,
        };
        let reason = match error_code {
            Some(_) => SessionCloseReason::Refused,
            None => SessionCloseReason::Transport(error.transport_failure()),
        };
        Self {
            stream_index: intent
                .and_then(|intent| intent.stream_index)
                .map_or(0, StreamIndex::get),
            reason,
            failure_kind: error.handshake_failure_kind(),
            error_code,
        }
    }
}

#[cfg(test)]
mod tests {
    use std::io::{Error, ErrorKind};

    use wdt_protocol::{ErrorCode, UuidIdentifier};

    use super::SessionClosedTrace;
    use crate::{ConnectionIntent, ConnectionPurpose, HandshakeFailureKind, SessionError, StreamIndex};

    #[test]
    fn a_handshake_failure_names_its_failure_kind_and_the_transport_reason() {
        let trace = SessionClosedTrace::of_failed_connection(
            &SessionError::Handshake(HandshakeFailureKind::HandshakeDeadline),
            None,
        );

        assert_eq!(trace.reason.wire_name(), "silenceTimeout");
        assert_eq!(trace.failure_kind, Some(HandshakeFailureKind::HandshakeDeadline));
        assert_eq!((trace.stream_index, trace.error_code), (0, None));
    }

    #[test]
    fn a_refusal_carries_its_error_code_and_a_data_stream_its_index() {
        let intent = ConnectionIntent::builder()
            .connection_purpose(ConnectionPurpose::TransferData)
            .transfer_identifier(UuidIdentifier::new("6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b".to_owned()).unwrap())
            .stream_index(StreamIndex::new(2).unwrap())
            .build();

        let refused = SessionClosedTrace::of_failed_connection(
            &SessionError::RefusedByPeer(ErrorCode::LimitExceeded),
            Some(&intent),
        );
        let unreachable = SessionClosedTrace::of_failed_connection(
            &SessionError::Io(Error::from(ErrorKind::ConnectionRefused)),
            None,
        );

        assert_eq!(refused.reason.wire_name(), "refused");
        assert_eq!(refused.error_code, Some(ErrorCode::LimitExceeded));
        assert_eq!(refused.stream_index, 2);
        assert_eq!(unreachable.reason.wire_name(), "connectionRefused");
    }
}
