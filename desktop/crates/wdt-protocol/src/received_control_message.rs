use crate::{ControlMessage, UuidIdentifier};

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum ReceivedControlMessage {
    Valid(ControlMessage),
    Malformed(MalformedControlMessage),
    UnsupportedType,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct MalformedControlMessage {
    pub is_error_message: bool,
    pub transfer_identifier: Option<UuidIdentifier>,
}
