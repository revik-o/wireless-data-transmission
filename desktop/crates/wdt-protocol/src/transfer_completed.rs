use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{EntryCount, SafeJsonInteger, UuidIdentifier};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct TransferCompleted {
    pub transfer_identifier: UuidIdentifier,
    pub verified_entry_count: EntryCount,
    pub failed_entry_count: EntryCount,
    pub received_bytes: SafeJsonInteger,
}

wire_object!(TransferCompleted);
