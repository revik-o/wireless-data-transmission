use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{CallCommandName, CallReplyText, CrossFieldRules, ProtocolError, UuidIdentifier};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct CallCommand {
    pub call_identifier: UuidIdentifier,
    pub command: CallCommandName,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub message_text: Option<CallReplyText>,
}

wire_object!(CallCommand);

impl CrossFieldRules for CallCommand {
    fn check_cross_field_rules(&self) -> Result<(), ProtocolError> {
        ProtocolError::malformed_unless(
            (self.command == CallCommandName::ReplyWithMessage) == self.message_text.is_some(),
        )
    }
}
