use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{TransferCancelReason, UuidIdentifier};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct TransferCancel {
    pub transfer_identifier: UuidIdentifier,
    pub reason: TransferCancelReason,
}

wire_object!(TransferCancel);
