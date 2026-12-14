use serde::{Deserialize, Serialize};

use crate::{EntryRestartReason, SafeJsonInteger};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(rename_all = "camelCase")]
pub struct EntryRestart {
    transfer_identifier: String,
    entry_index: u32,
    reason: EntryRestartReason,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    size_bytes: Option<SafeJsonInteger>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    modified_at_epoch_milliseconds: Option<SafeJsonInteger>,
}

impl EntryRestart {
    pub fn transfer_identifier(&self) -> &str {
        &self.transfer_identifier
    }

    pub fn entry_index(&self) -> u32 {
        self.entry_index
    }

    pub fn reason(&self) -> EntryRestartReason {
        self.reason
    }

    pub fn size_bytes(&self) -> Option<SafeJsonInteger> {
        self.size_bytes
    }

    pub fn modified_at_epoch_milliseconds(&self) -> Option<SafeJsonInteger> {
        self.modified_at_epoch_milliseconds
    }
}
