use serde::{Deserialize, Serialize};

use crate::string_only::wire_string;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub enum ClipboardContentKind {
    #[serde(rename = "none")]
    NoClipboardContent,
    Image,
    Files,
}

wire_string!(ClipboardContentKind);
