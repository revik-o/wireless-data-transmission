use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{BoundedVector, CrossFieldRules, EntryKind, ManifestEntry, ProtocolError, ProtocolLimits, UuidIdentifier};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct ManifestBatch {
    pub transfer_identifier: UuidIdentifier,
    pub entries: BoundedVector<ManifestEntry, 0, { ProtocolLimits::MAXIMUM_MANIFEST_BATCH_ENTRIES }>,
    pub manifest_complete: bool,
}

wire_object!(ManifestBatch);

impl CrossFieldRules for ManifestBatch {
    fn check_cross_field_rules(&self) -> Result<(), ProtocolError> {
        let is_consecutive = self
            .entries
            .windows(2)
            .all(|pair| pair[0].entry_index.get() + 1 == pair[1].entry_index.get());
        let directories_are_empty = self
            .entries
            .iter()
            .all(|entry| entry.entry_kind != EntryKind::Directory || entry.size_bytes.get() == 0);
        ProtocolError::malformed_unless(
            is_consecutive && directories_are_empty && (self.manifest_complete || !self.entries.is_empty()),
        )
    }
}

impl ManifestBatch {
    pub fn check_against_offer(&self, offer_item_count: u64) -> Result<(), ProtocolError> {
        ProtocolError::malformed_unless(
            self.entries
                .iter()
                .all(|entry| entry.item_index.get() < offer_item_count),
        )
    }
}
