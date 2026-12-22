use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{BoundedVector, ChunkAcknowledgement, ProtocolLimits, UuidIdentifier};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct ChunkAcknowledgementBatch {
    pub transfer_identifier: UuidIdentifier,
    pub acknowledgements:
        BoundedVector<ChunkAcknowledgement, 1, { ProtocolLimits::MAXIMUM_ACKNOWLEDGEMENTS_PER_BATCH }>,
}

wire_object!(ChunkAcknowledgementBatch);
