use serde::{Deserialize, Serialize};

use crate::SasValue;
use crate::object_only::wire_object;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct SasReveal {
    pub responder_nonce: SasValue,
}

wire_object!(SasReveal);
