use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{CrossFieldRules, PairingFailureReason, ProtocolError};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct PairingResult {
    pub trusted: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub failure_reason: Option<PairingFailureReason>,
}

wire_object!(PairingResult);

impl CrossFieldRules for PairingResult {
    fn check_cross_field_rules(&self) -> Result<(), ProtocolError> {
        ProtocolError::malformed_unless(self.trusted == self.failure_reason.is_none())
    }
}
