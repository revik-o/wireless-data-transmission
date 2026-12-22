use serde::{Deserialize, Serialize};

use crate::string_only::wire_string;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub enum PairingFailureReason {
    Busy,
    PairingRejected,
    SasMismatch,
    Cancelled,
    PairingTimedOut,
}

wire_string!(PairingFailureReason);
