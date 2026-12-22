use serde::{Deserialize, Serialize};

use crate::PairingToken;
use crate::object_only::wire_object;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct PairingRequest {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub pairing_token: Option<PairingToken>,
}

wire_object!(PairingRequest);
