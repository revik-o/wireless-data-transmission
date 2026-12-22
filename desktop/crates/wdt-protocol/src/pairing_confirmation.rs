use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct PairingConfirmation {
    pub sas_confirmed: bool,
}

wire_object!(PairingConfirmation);
