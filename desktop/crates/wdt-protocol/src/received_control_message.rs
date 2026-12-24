use crate::{ControlMessage, Error, ErrorCode, UuidIdentifier};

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

impl MalformedControlMessage {
    pub fn into_internal_error(self) -> Error {
        Error::builder()
            .code(ErrorCode::InternalError)
            .maybe_transfer_identifier(self.transfer_identifier)
            .build()
    }
}
