use crate::ProtocolError;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum DatagramKind {
    Announce,
    Query,
    Reply,
    Goodbye,
}

impl DatagramKind {
    pub fn from_byte(byte: u8) -> Result<Self, ProtocolError> {
        match byte {
            1 => Ok(Self::Announce),
            2 => Ok(Self::Query),
            3 => Ok(Self::Reply),
            4 => Ok(Self::Goodbye),
            _ => Err(ProtocolError::DatagramDropped),
        }
    }
}
