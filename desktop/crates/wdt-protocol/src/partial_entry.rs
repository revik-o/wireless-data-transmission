use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{ChunkIndexRangeList, EntryIndex, RestartCount};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct PartialEntry {
    pub entry_index: EntryIndex,
    pub restart_count: RestartCount,
    pub verified_chunk_index_ranges: ChunkIndexRangeList,
}

wire_object!(PartialEntry);
