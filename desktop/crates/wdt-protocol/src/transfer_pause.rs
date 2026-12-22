use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{TransferPauseReason, UuidIdentifier};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct TransferPause {
    pub transfer_identifier: UuidIdentifier,
    pub reason: TransferPauseReason,
}

wire_object!(TransferPause);
