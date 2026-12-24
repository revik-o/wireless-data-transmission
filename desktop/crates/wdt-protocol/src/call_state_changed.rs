use std::fmt;

use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{CallState, ContactPhotoBase64, PersonText, SafeJsonInteger, UuidIdentifier};

#[derive(Clone, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct CallStateChanged {
    pub call_identifier: UuidIdentifier,
    pub call_state: CallState,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub phone_number: Option<PersonText>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub contact_display_name: Option<PersonText>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub contact_photo_jpeg_base64: Option<ContactPhotoBase64>,
    pub started_at_epoch_milliseconds: SafeJsonInteger,
}

wire_object!(CallStateChanged);

impl fmt::Debug for CallStateChanged {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("CallStateChanged")
            .field("call_identifier", &self.call_identifier)
            .field("call_state", &self.call_state)
            .field("started_at_epoch_milliseconds", &self.started_at_epoch_milliseconds)
            .finish_non_exhaustive()
    }
}

#[cfg(test)]
mod tests {
    use super::CallStateChanged;
    use crate::{CallState, ContactPhotoBase64, PersonText, SafeJsonInteger, UuidIdentifier};

    #[test]
    fn prints_no_phone_number_name_or_photo() {
        let event = CallStateChanged::builder()
            .call_identifier(UuidIdentifier::new("6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b".to_owned()).unwrap())
            .call_state(CallState::Ringing)
            .phone_number(PersonText::new("+380441234567".to_owned()).unwrap())
            .contact_display_name(PersonText::new("Secret name".to_owned()).unwrap())
            .contact_photo_jpeg_base64(ContactPhotoBase64::new("/9j/Secret0=".to_owned()).unwrap())
            .started_at_epoch_milliseconds(SafeJsonInteger::new(1).unwrap())
            .build();

        let printed = format!("{event:?} {event:#?}");

        assert!(printed.contains("Ringing"), "{printed}");
        for secret in ["380441234567", "Secret name", "Secret0"] {
            assert!(!printed.contains(secret), "{printed}");
        }
    }
}
