use serde::{Deserialize, Serialize};

use crate::UuidIdentifier;
use crate::object_only::wire_object;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct ClipboardFilesRequest {
    pub clipboard_item_identifier: UuidIdentifier,
    pub transfer_identifier: UuidIdentifier,
}

wire_object!(ClipboardFilesRequest);
