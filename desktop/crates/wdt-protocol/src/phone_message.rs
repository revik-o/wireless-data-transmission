use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{PersonText, PhoneMessageText, SafeJsonInteger, UuidIdentifier};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct PhoneMessage {
    pub message_identifier: UuidIdentifier,
    pub sender_address: PersonText,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub contact_display_name: Option<PersonText>,
    pub message_text: PhoneMessageText,
    pub text_truncated: bool,
    pub received_at_epoch_milliseconds: SafeJsonInteger,
}

wire_object!(PhoneMessage);
