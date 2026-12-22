use wdt_protocol::{ControlMessage, ErrorCode, Record, UuidIdentifier};

use crate::TransportFailure;

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum SessionEndReason {
    PeerClosed,
    ClosedLocally,
    RefusedLocally(ErrorCode),
    BindingDeadlineMissed,
    Failed(TransportFailure),
}

#[derive(Debug, PartialEq, Eq)]
pub enum SessionInbound {
    Message(ControlMessage),
    Record(Record),
    MalformedTransferMessage(UuidIdentifier),
    Ended(SessionEndReason),
}
