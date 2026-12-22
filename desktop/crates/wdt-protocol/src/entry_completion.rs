use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{CrossFieldRules, EntryErrorCode, EntryIndex, EntryOutcome, ProtocolError, SavedRelativePath};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct EntryCompletion {
    pub entry_index: EntryIndex,
    pub outcome: EntryOutcome,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub error_code: Option<EntryErrorCode>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub saved_relative_path: Option<SavedRelativePath>,
}

wire_object!(EntryCompletion);

impl CrossFieldRules for EntryCompletion {
    fn check_cross_field_rules(&self) -> Result<(), ProtocolError> {
        let has_failed = self.outcome == EntryOutcome::Failed;
        ProtocolError::malformed_unless(
            has_failed == self.error_code.is_some() && !(has_failed && self.saved_relative_path.is_some()),
        )
    }
}
