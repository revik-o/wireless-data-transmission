use crate::{DatagramKind, DiscoveryPayload, ProtocolError};

const MAGIC: &[u8; 4] = b"WDTD";
const SUPPORTED_VERSION: u8 = 1;
const HEADER_BYTES: usize = 6;

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct DiscoveryDatagram {
    pub kind: DatagramKind,
    pub payload: DiscoveryPayload,
}

impl DiscoveryDatagram {
    pub fn decode(datagram: &[u8]) -> Result<Self, ProtocolError> {
        let header = datagram.get(..HEADER_BYTES).ok_or(ProtocolError::DatagramDropped)?;
        ProtocolError::invalid_unless(
            header.starts_with(MAGIC) && header[4] == SUPPORTED_VERSION,
            "datagram header",
        )
        .map_err(|_| ProtocolError::DatagramDropped)?;
        Ok(Self {
            kind: DatagramKind::from_byte(header[5])?,
            payload: DiscoveryPayload::decode(&datagram[HEADER_BYTES..])?,
        })
    }
}
