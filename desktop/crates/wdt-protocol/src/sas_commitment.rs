use serde::{Deserialize, Serialize};

use crate::SasValue;
use crate::object_only::wire_object;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct SasCommitment {
    pub commitment: SasValue,
}

wire_object!(SasCommitment);
