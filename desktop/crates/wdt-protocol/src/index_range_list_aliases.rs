use crate::{IndexRangeList, ProtocolLimits};

pub type EntryIndexRangeList = IndexRangeList<{ ProtocolLimits::MAXIMUM_ENTRY_INDEX }, 0, { usize::MAX }>;
pub type ChunkIndexRangeList = IndexRangeList<{ ProtocolLimits::MAXIMUM_ENCODED_CHUNK_INDEX }, 0, { usize::MAX }>;
