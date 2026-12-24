use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{
    BoundedVector, ClipboardContentKind, CrossFieldRules, ItemCount, ItemKind, OfferItem, ProtocolError,
    ProtocolLimits, SafeJsonInteger, TransferTitle, UuidIdentifier,
};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct TransferOffer {
    pub transfer_identifier: UuidIdentifier,
    pub title: TransferTitle,
    pub item_count: ItemCount,
    pub items: BoundedVector<OfferItem, 1, { ProtocolLimits::MAXIMUM_LISTED_OFFER_ITEMS }>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub total_bytes_estimate: Option<SafeJsonInteger>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub total_entry_count_estimate: Option<SafeJsonInteger>,
    pub manifest_streaming: bool,
    pub clipboard_content_kind: ClipboardContentKind,
    pub sent_at_epoch_milliseconds: SafeJsonInteger,
}

wire_object!(TransferOffer);

impl CrossFieldRules for TransferOffer {
    fn check_cross_field_rules(&self) -> Result<(), ProtocolError> {
        let listed_item_count = usize::try_from(self.item_count.get())
            .map(|item_count| item_count.min(ProtocolLimits::MAXIMUM_LISTED_OFFER_ITEMS));
        let has_consecutive_items = self
            .items
            .iter()
            .enumerate()
            .all(|(position, item)| usize::try_from(item.item_index.get()) == Ok(position));
        ProtocolError::malformed_unless(listed_item_count == Ok(self.items.len()) && has_consecutive_items)
    }
}

impl TransferOffer {
    pub fn meets_clipboard_requirements(&self) -> bool {
        let (maximum_bytes, allowed_entries) = match self.clipboard_content_kind {
            ClipboardContentKind::NoClipboardContent => return true,
            ClipboardContentKind::Image => (ProtocolLimits::CLIPBOARD_IMAGE_MAXIMUM_BYTES, 1..=1),
            ClipboardContentKind::Files => (
                ProtocolLimits::CLIPBOARD_FILES_MAXIMUM_BYTES,
                self.item_count.get()..=ProtocolLimits::CLIPBOARD_FILES_MAXIMUM_ENTRIES,
            ),
        };
        let is_single_file = self.items.len() == 1 && self.items[0].item_kind == ItemKind::File;
        let within_limits = matches!(
            (self.total_bytes_estimate, self.total_entry_count_estimate),
            (Some(bytes), Some(entries)) if bytes.get() <= maximum_bytes && allowed_entries.contains(&entries.get())
        );
        !self.manifest_streaming
            && within_limits
            && (self.clipboard_content_kind != ClipboardContentKind::Image || is_single_file)
    }
}
