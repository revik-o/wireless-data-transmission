use serde::{Deserialize, Serialize};

use crate::ChunkRejectionReason;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(rename_all = "camelCase")]
pub struct ChunkRejection {
    transfer_identifier: String,
    entry_index: u32,
    chunk_index: u32,
    reason: ChunkRejectionReason,
}

impl ChunkRejection {
    pub fn transfer_identifier(&self) -> &str {
        &self.transfer_identifier
    }

    pub fn entry_index(&self) -> u32 {
        self.entry_index
    }

    pub fn chunk_index(&self) -> u32 {
        self.chunk_index
    }

    pub fn reason(&self) -> ChunkRejectionReason {
        self.reason
    }
}
