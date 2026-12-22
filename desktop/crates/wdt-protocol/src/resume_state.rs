use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{CrossFieldRules, EntryCount, EntryIndexRangeList, PartialEntry, ProtocolError, UuidIdentifier};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct ResumeState {
    pub transfer_identifier: UuidIdentifier,
    pub manifest_entry_count: EntryCount,
    pub completed_entry_index_ranges: EntryIndexRangeList,
    pub failed_entry_index_ranges: EntryIndexRangeList,
    pub partial_entries: Vec<PartialEntry>,
    pub resume_state_complete: bool,
}

wire_object!(ResumeState);

impl CrossFieldRules for ResumeState {
    fn check_cross_field_rules(&self) -> Result<(), ProtocolError> {
        let partial_is_listed = |entry: &PartialEntry| {
            self.completed_entry_index_ranges.contains(entry.entry_index.get())
                || self.failed_entry_index_ranges.contains(entry.entry_index.get())
        };
        ProtocolError::malformed_unless(
            !self
                .completed_entry_index_ranges
                .intersects(&self.failed_entry_index_ranges)
                && !self.partial_entries.iter().any(partial_is_listed),
        )
    }
}
