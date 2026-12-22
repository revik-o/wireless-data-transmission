use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{EntryIndex, EntryUnavailableReason, UuidIdentifier};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct EntryUnavailable {
    pub transfer_identifier: UuidIdentifier,
    pub entry_index: EntryIndex,
    pub reason: EntryUnavailableReason,
}

wire_object!(EntryUnavailable);
