use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{EntryIndex, IndexRangeList, ProtocolLimits};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct ChunkAcknowledgement {
    pub entry_index: EntryIndex,
    pub chunk_index_ranges: IndexRangeList<
        { ProtocolLimits::MAXIMUM_ENCODED_CHUNK_INDEX },
        1,
        { ProtocolLimits::MAXIMUM_CHUNK_RANGES_PER_ACKNOWLEDGEMENT },
    >,
}

wire_object!(ChunkAcknowledgement);
