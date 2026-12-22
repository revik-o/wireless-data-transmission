use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{BoundedVector, CrossFieldRules, EntryEnd, ProtocolError, ProtocolLimits, UuidIdentifier};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct EntryEndBatch {
    pub transfer_identifier: UuidIdentifier,
    pub entries: BoundedVector<EntryEnd, 1, { ProtocolLimits::MAXIMUM_BATCH_ENTRIES }>,
}

wire_object!(EntryEndBatch);

impl CrossFieldRules for EntryEndBatch {
    fn check_cross_field_rules(&self) -> Result<(), ProtocolError> {
        self.entries
            .iter()
            .try_for_each(CrossFieldRules::check_cross_field_rules)
    }
}
