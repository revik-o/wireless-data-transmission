use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{CallState, ContactPhotoBase64, PersonText, SafeJsonInteger, UuidIdentifier};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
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
