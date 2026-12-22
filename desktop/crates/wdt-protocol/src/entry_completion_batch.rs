use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{BoundedVector, CrossFieldRules, EntryCompletion, ProtocolError, ProtocolLimits, UuidIdentifier};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct EntryCompletionBatch {
    pub transfer_identifier: UuidIdentifier,
    pub entries: BoundedVector<EntryCompletion, 1, { ProtocolLimits::MAXIMUM_BATCH_ENTRIES }>,
}

wire_object!(EntryCompletionBatch);

impl CrossFieldRules for EntryCompletionBatch {
    fn check_cross_field_rules(&self) -> Result<(), ProtocolError> {
        self.entries
            .iter()
            .try_for_each(CrossFieldRules::check_cross_field_rules)
    }
}
