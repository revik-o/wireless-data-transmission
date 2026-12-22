use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{CrossFieldRules, ItemKind, PathComponent, ProtocolError, SafeJsonInteger};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct ClipboardFileItem {
    pub display_name: PathComponent,
    pub item_kind: ItemKind,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub size_bytes: Option<SafeJsonInteger>,
}

wire_object!(ClipboardFileItem);

impl CrossFieldRules for ClipboardFileItem {
    fn check_cross_field_rules(&self) -> Result<(), ProtocolError> {
        ProtocolError::malformed_unless(self.item_kind == ItemKind::File || self.size_bytes.is_none())
    }
}
