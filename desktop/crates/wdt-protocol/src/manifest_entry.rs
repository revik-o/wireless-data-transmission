use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{EntryIndex, EntryKind, ItemIndex, SafeJsonInteger};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct ManifestEntry {
    pub entry_index: EntryIndex,
    pub item_index: ItemIndex,
    pub relative_path: String,
    pub entry_kind: EntryKind,
    pub size_bytes: SafeJsonInteger,
    pub modified_at_epoch_milliseconds: SafeJsonInteger,
}

wire_object!(ManifestEntry);
