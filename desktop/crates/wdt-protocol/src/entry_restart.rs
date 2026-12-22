use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{EntryIndex, PositiveRestartCount, RestartReason, SafeJsonInteger, UuidIdentifier};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct EntryRestart {
    pub transfer_identifier: UuidIdentifier,
    pub entry_index: EntryIndex,
    pub reason: RestartReason,
    pub restart_count: PositiveRestartCount,
    pub size_bytes: SafeJsonInteger,
    pub modified_at_epoch_milliseconds: SafeJsonInteger,
}

wire_object!(EntryRestart);
