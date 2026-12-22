use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{ChunkIndex, ChunkRejectionReason, EntryIndex, UuidIdentifier};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct ChunkRejection {
    pub transfer_identifier: UuidIdentifier,
    pub entry_index: EntryIndex,
    pub chunk_index: ChunkIndex,
    pub reason: ChunkRejectionReason,
}

wire_object!(ChunkRejection);
