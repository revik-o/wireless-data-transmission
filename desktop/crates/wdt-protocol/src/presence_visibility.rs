use serde::{Deserialize, Serialize};

use crate::string_only::wire_string;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub enum PresenceVisibility {
    Everyone,
    TrustedOnly,
    Hidden,
}

wire_string!(PresenceVisibility);
