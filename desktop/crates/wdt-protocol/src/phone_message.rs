use std::fmt;

use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{PersonText, PhoneMessageText, SafeJsonInteger, UuidIdentifier};

#[derive(Clone, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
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

impl fmt::Debug for PhoneMessage {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("PhoneMessage")
            .field("message_identifier", &self.message_identifier)
            .field("text_truncated", &self.text_truncated)
            .field("received_at_epoch_milliseconds", &self.received_at_epoch_milliseconds)
            .finish_non_exhaustive()
    }
}

#[cfg(test)]
mod tests {
    use super::PhoneMessage;
    use crate::{PersonText, PhoneMessageText, SafeJsonInteger, UuidIdentifier};

    #[test]
    fn prints_no_phone_number_name_or_message_text() {
        let message = PhoneMessage::builder()
            .message_identifier(UuidIdentifier::new("6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b".to_owned()).unwrap())
            .sender_address(PersonText::new("+380441234567".to_owned()).unwrap())
            .contact_display_name(PersonText::new("Secret name".to_owned()).unwrap())
            .message_text(PhoneMessageText::new("Secret words".to_owned()).unwrap())
            .text_truncated(false)
            .received_at_epoch_milliseconds(SafeJsonInteger::new(1).unwrap())
            .build();

        let printed = format!("{message:?} {message:#?}");

        assert!(printed.contains("6f1c2a9e"), "{printed}");
        for secret in ["380441234567", "Secret name", "Secret words"] {
            assert!(!printed.contains(secret), "{printed}");
        }
    }
}
