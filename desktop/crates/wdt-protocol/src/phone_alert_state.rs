use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{BoundedVector, CallCommandName, CrossFieldRules, ProtocolError, ProtocolLimits};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct PhoneAlertState {
    pub call_events_shared: bool,
    pub message_events_shared: bool,
    pub call_commands_allowed: BoundedVector<CallCommandName, 0, { ProtocolLimits::MAXIMUM_CALL_COMMANDS }>,
}

wire_object!(PhoneAlertState);

impl CrossFieldRules for PhoneAlertState {
    fn check_cross_field_rules(&self) -> Result<(), ProtocolError> {
        let has_repeated_command = self
            .call_commands_allowed
            .iter()
            .enumerate()
            .any(|(position, command)| {
                self.call_commands_allowed
                    .iter()
                    .skip(position + 1)
                    .any(|other| other == command)
            });
        ProtocolError::malformed_unless(!has_repeated_command)
    }
}
