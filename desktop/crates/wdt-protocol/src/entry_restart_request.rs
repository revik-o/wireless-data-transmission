use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{EntryIndex, RestartCount, RestartReason, UuidIdentifier};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct EntryRestartRequest {
    pub transfer_identifier: UuidIdentifier,
    pub entry_index: EntryIndex,
    pub reason: RestartReason,
    pub restart_count: RestartCount,
}

wire_object!(EntryRestartRequest);
