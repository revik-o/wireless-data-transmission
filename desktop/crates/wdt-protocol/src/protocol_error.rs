#[derive(Debug, PartialEq, Eq, thiserror::Error)]
pub enum ProtocolError {
    #[error("{value} exceeds the largest integer that protocol JSON allows ({maximum})")]
    IntegerExceedsSafeRange { value: u64, maximum: u64 },
    #[error("{value} is outside the range {minimum} to {maximum}")]
    IntegerOutOfRange { value: u64, minimum: u64, maximum: u64 },
    #[error("invalid value: {0}")]
    InvalidValue(&'static str),
    #[error("protocol violation")]
    ProtocolViolation,
    #[error("malformed message")]
    MalformedMessage,
    #[error("unsupported message type")]
    UnsupportedMessageType,
    #[error("not a WDT pairing code")]
    InvalidQrCode,
    #[error("pairing code made by a newer version of WDT")]
    NewerVersionQrCode,
    #[error("address is not a local address")]
    AddressNotLocal,
    #[error("discovery datagram dropped")]
    DatagramDropped,
    #[error("encoding failed: {0}")]
    EncodingFailed(String),
}

impl ProtocolError {
    pub(crate) fn malformed_unless(condition: bool) -> Result<(), Self> {
        if condition { Ok(()) } else { Err(Self::MalformedMessage) }
    }

    pub(crate) fn violation_unless(condition: bool) -> Result<(), Self> {
        if condition {
            Ok(())
        } else {
            Err(Self::ProtocolViolation)
        }
    }

    pub(crate) fn qr_code_unless(condition: bool) -> Result<(), Self> {
        if condition { Ok(()) } else { Err(Self::InvalidQrCode) }
    }

    pub(crate) fn invalid_unless(condition: bool, description: &'static str) -> Result<(), Self> {
        if condition {
            Ok(())
        } else {
            Err(Self::InvalidValue(description))
        }
    }
}
