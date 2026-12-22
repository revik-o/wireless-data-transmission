use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{
    CrossFieldRules, ParallelStreamCount, ProtocolError, SafeJsonInteger, TransferDecisionKind, UuidIdentifier,
};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct TransferDecision {
    pub transfer_identifier: UuidIdentifier,
    pub decision: TransferDecisionKind,
    pub trust_sender: bool,
    pub maximum_parallel_streams: ParallelStreamCount,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub required_bytes: Option<SafeJsonInteger>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub available_bytes: Option<SafeJsonInteger>,
}

wire_object!(TransferDecision);

impl CrossFieldRules for TransferDecision {
    fn check_cross_field_rules(&self) -> Result<(), ProtocolError> {
        let storage_fields = [self.required_bytes, self.available_bytes];
        let is_insufficient_storage = self.decision == TransferDecisionKind::InsufficientStorage;
        ProtocolError::malformed_unless(
            storage_fields
                .iter()
                .all(|field| field.is_some() == is_insufficient_storage)
                && (!self.trust_sender || self.decision == TransferDecisionKind::Accepted),
        )
    }
}

impl TransferDecision {
    pub fn check_against_receiver(
        &self,
        receiver_maximum_parallel_streams: ParallelStreamCount,
    ) -> Result<(), ProtocolError> {
        ProtocolError::malformed_unless(self.maximum_parallel_streams <= receiver_maximum_parallel_streams)
    }
}
