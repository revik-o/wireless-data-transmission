use serde::{Deserialize, Serialize};

use crate::string_only::wire_string;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub enum TransferDecisionKind {
    Accepted,
    Declined,
    Busy,
    InsufficientStorage,
}

wire_string!(TransferDecisionKind);
