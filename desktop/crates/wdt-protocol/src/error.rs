use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{ErrorCode, LogDetail, UuidIdentifier};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct Error {
    pub code: ErrorCode,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub transfer_identifier: Option<UuidIdentifier>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub detail: Option<LogDetail>,
}

wire_object!(Error);
