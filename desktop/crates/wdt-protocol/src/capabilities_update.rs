use serde::{Deserialize, Serialize};

use crate::CapabilityList;
use crate::object_only::wire_object;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct CapabilitiesUpdate {
    pub capabilities: CapabilityList,
}

wire_object!(CapabilitiesUpdate);
