use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{ItemIndex, ItemKind, PathComponent, SafeJsonInteger};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct OfferItem {
    pub item_index: ItemIndex,
    pub display_name: PathComponent,
    pub item_kind: ItemKind,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub size_bytes: Option<SafeJsonInteger>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub entry_count_estimate: Option<SafeJsonInteger>,
}

wire_object!(OfferItem);
