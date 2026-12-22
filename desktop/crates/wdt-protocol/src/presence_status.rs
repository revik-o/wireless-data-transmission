use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{BatteryPercent, PresenceVisibility};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct PresenceStatus {
    pub visibility: PresenceVisibility,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub battery_percent: Option<BatteryPercent>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub charging: Option<bool>,
}

wire_object!(PresenceStatus);
