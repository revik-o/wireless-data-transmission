use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct PhoneAlertSubscription {
    pub enabled: bool,
}

wire_object!(PhoneAlertSubscription);
