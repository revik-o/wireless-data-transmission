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
        ProtocolError::malformed_unless(
            self.keeps_its_kinds_apart()
                && self.lists_partial_entries_in_ascending_order()
                && self.stays_below_its_manifest_entry_count(),
        )
    }
}

impl ResumeState {
    fn keeps_its_kinds_apart(&self) -> bool {
        let partial_is_listed = |entry: &PartialEntry| {
            self.completed_entry_index_ranges.contains(entry.entry_index.get())
                || self.failed_entry_index_ranges.contains(entry.entry_index.get())
        };
        !self
            .completed_entry_index_ranges
            .intersects(&self.failed_entry_index_ranges)
            && !self.partial_entries.iter().any(partial_is_listed)
    }

    fn lists_partial_entries_in_ascending_order(&self) -> bool {
        self.partial_entries
            .windows(2)
            .all(|pair| pair[0].entry_index < pair[1].entry_index)
    }

    fn stays_below_its_manifest_entry_count(&self) -> bool {
        let manifest_entry_count = self.manifest_entry_count.get();
        [&self.completed_entry_index_ranges, &self.failed_entry_index_ranges]
            .into_iter()
            .filter_map(|list| list.ranges().last())
            .all(|range| range.last() < manifest_entry_count)
            && self.partial_entries.iter().all(|entry| {
                entry.entry_index.get() < manifest_entry_count || entry.verified_chunk_index_ranges.ranges().is_empty()
            })
    }
}
