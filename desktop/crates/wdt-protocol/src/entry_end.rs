use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{
    ChunkCount, ChunkGeometry, CrossFieldRules, EntryIndex, LowercaseHexDigest, ProtocolError, SafeJsonInteger,
};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct EntryEnd {
    pub entry_index: EntryIndex,
    pub size_bytes: SafeJsonInteger,
    pub chunk_count: ChunkCount,
    pub entry_digest: LowercaseHexDigest,
}

wire_object!(EntryEnd);

impl CrossFieldRules for EntryEnd {
    fn check_cross_field_rules(&self) -> Result<(), ProtocolError> {
        ProtocolError::malformed_unless(self.chunk_count.get() == ChunkGeometry::chunk_count(self.size_bytes.get()))
    }
}
