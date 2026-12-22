use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{
    BoundedVector, ClipboardFileItem, ClipboardItemKind, ClipboardText, CrossFieldRules, DeviceName, FileItemCount,
    ProtocolError, ProtocolLimits, SafeJsonInteger, UuidIdentifier,
};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct ClipboardItem {
    pub clipboard_item_identifier: UuidIdentifier,
    pub content_kind: ClipboardItemKind,
    pub created_at_epoch_milliseconds: SafeJsonInteger,
    pub source_device_name: DeviceName,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub text: Option<ClipboardText>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub file_item_count: Option<FileItemCount>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub file_items:
        Option<BoundedVector<ClipboardFileItem, 1, { ProtocolLimits::MAXIMUM_LISTED_CLIPBOARD_FILE_ITEMS }>>,
}

wire_object!(ClipboardItem);

impl CrossFieldRules for ClipboardItem {
    fn check_cross_field_rules(&self) -> Result<(), ProtocolError> {
        let has_text = self.content_kind != ClipboardItemKind::Files;
        let has_files = !has_text;
        let listed_count_fits = match (&self.file_items, self.file_item_count) {
            (Some(file_items), Some(file_item_count)) => {
                u64::try_from(file_items.len()).is_ok_and(|length| length <= file_item_count.get())
            }
            _ => true,
        };
        ProtocolError::malformed_unless(
            self.text.is_some() == has_text
                && self.file_item_count.is_some() == has_files
                && self.file_items.is_some() == has_files
                && listed_count_fits,
        )?;
        self.file_items
            .iter()
            .flat_map(|file_items| file_items.iter())
            .try_for_each(CrossFieldRules::check_cross_field_rules)
    }
}
