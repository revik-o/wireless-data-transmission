use std::fmt::{self, Debug, Formatter};

use crate::{ProtocolError, ProtocolLimits};

#[derive(Clone, PartialEq, Eq, bon::Builder)]
pub struct DataSegment {
    pub entry_index: u32,
    pub chunk_index: u32,
    pub segment_offset: u32,
    pub payload: Vec<u8>,
}

impl Debug for DataSegment {
    fn fmt(&self, formatter: &mut Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("DataSegment")
            .field("entry_index", &self.entry_index)
            .field("chunk_index", &self.chunk_index)
            .field("segment_offset", &self.segment_offset)
            .field("length", &self.payload.len())
            .finish_non_exhaustive()
    }
}

impl DataSegment {
    pub(crate) fn check_limits(&self) -> Result<(), ProtocolError> {
        let segment_end = u64::from(self.segment_offset) + self.payload.len() as u64;
        ProtocolError::violation_unless(
            (1..=ProtocolLimits::MAXIMUM_DATA_SEGMENT_PAYLOAD_BYTES).contains(&self.payload.len())
                && segment_end <= ProtocolLimits::CHUNK_SIZE_BYTES
                && u64::from(self.entry_index) < ProtocolLimits::MAXIMUM_ENTRIES_PER_TRANSFER
                && u64::from(self.chunk_index) <= ProtocolLimits::MAXIMUM_CHUNK_INDEX,
        )
    }
}
