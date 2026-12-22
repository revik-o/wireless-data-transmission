use crate::{ProtocolError, ProtocolLimits};

#[derive(Clone, Debug, PartialEq, Eq, bon::Builder)]
pub struct ChunkEnd {
    pub entry_index: u32,
    pub chunk_index: u32,
    pub chunk_length: u32,
    pub blake3_digest: [u8; 32],
}

impl ChunkEnd {
    pub(crate) fn check_limits(&self) -> Result<(), ProtocolError> {
        ProtocolError::violation_unless(
            u64::from(self.entry_index) < ProtocolLimits::MAXIMUM_ENTRIES_PER_TRANSFER
                && u64::from(self.chunk_index) <= ProtocolLimits::MAXIMUM_CHUNK_INDEX
                && u64::from(self.chunk_length) <= ProtocolLimits::CHUNK_SIZE_BYTES,
        )
    }
}
