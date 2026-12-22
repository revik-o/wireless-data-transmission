use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{CallCommandName, CallCommandOutcome, LogDetail, UuidIdentifier};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct CallCommandResult {
    pub call_identifier: UuidIdentifier,
    pub command: CallCommandName,
    pub outcome: CallCommandOutcome,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub detail: Option<LogDetail>,
}

wire_object!(CallCommandResult);
