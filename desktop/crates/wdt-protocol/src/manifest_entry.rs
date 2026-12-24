use std::fmt::{self, Debug, Formatter};

use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{EntryIndex, EntryKind, ItemIndex, SafeJsonInteger, UncheckedRelativePath};

#[derive(Clone, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct ManifestEntry {
    pub entry_index: EntryIndex,
    pub item_index: ItemIndex,
    pub relative_path: UncheckedRelativePath,
    pub entry_kind: EntryKind,
    pub size_bytes: SafeJsonInteger,
    pub modified_at_epoch_milliseconds: SafeJsonInteger,
}

wire_object!(ManifestEntry);

impl Debug for ManifestEntry {
    fn fmt(&self, formatter: &mut Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("ManifestEntry")
            .field("entry_index", &self.entry_index)
            .field("item_index", &self.item_index)
            .field("entry_kind", &self.entry_kind)
            .field("size_bytes", &self.size_bytes)
            .finish_non_exhaustive()
    }
}
