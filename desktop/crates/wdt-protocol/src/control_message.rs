use serde::{Deserialize, Serialize};

use crate::{ChunkRejection, EntryRestart};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type", rename_all = "camelCase")]
pub enum ControlMessage {
    ChunkRejection(ChunkRejection),
    EntryRestart(EntryRestart),
}

#[cfg(test)]
mod tests {
    use serde_json::{Value, json};

    use super::ControlMessage;
    use crate::{ChunkRejection, ChunkRejectionReason, EntryRestart, EntryRestartReason, SafeJsonInteger};

    #[test]
    fn chunk_rejection_fields_are_camel_case_on_the_wire() {
        let control_message = ControlMessage::ChunkRejection(
            ChunkRejection::builder()
                .transfer_identifier("transfer-1".to_owned())
                .entry_index(3)
                .chunk_index(512)
                .reason(ChunkRejectionReason::DigestMismatch)
                .build(),
        );

        let encoded: Value = serde_json::to_value(&control_message).unwrap();

        assert_eq!(
            encoded,
            json!({
                "type": "chunkRejection",
                "transferIdentifier": "transfer-1",
                "entryIndex": 3,
                "chunkIndex": 512,
                "reason": "digestMismatch"
            })
        );
    }

    #[test]
    fn entry_restart_omits_absent_optional_fields() {
        let control_message = ControlMessage::EntryRestart(
            EntryRestart::builder()
                .transfer_identifier("transfer-2".to_owned())
                .entry_index(0)
                .reason(EntryRestartReason::PartialDataLost)
                .build(),
        );

        let encoded: Value = serde_json::to_value(&control_message).unwrap();

        assert_eq!(encoded.get("sizeBytes"), None);
        assert_eq!(encoded.get("modifiedAtEpochMilliseconds"), None);
        assert_eq!(encoded.get("type"), Some(&json!("entryRestart")));
    }

    #[test]
    fn unknown_fields_are_ignored_on_decode() {
        let encoded = json!({
            "type": "entryRestart",
            "transferIdentifier": "transfer-3",
            "entryIndex": 1,
            "reason": "sourceChanged",
            "sizeBytes": 42,
            "futureField": true
        });

        let decoded: ControlMessage = serde_json::from_value(encoded).unwrap();

        let expected = EntryRestart::builder()
            .transfer_identifier("transfer-3".to_owned())
            .entry_index(1)
            .reason(EntryRestartReason::SourceChanged)
            .size_bytes(SafeJsonInteger::new(42).unwrap())
            .build();
        assert_eq!(decoded, ControlMessage::EntryRestart(expected));
    }

    #[test]
    fn decoding_a_size_above_two_to_the_fifty_third_minus_one_fails() {
        let encoded = json!({
            "type": "entryRestart",
            "transferIdentifier": "transfer-4",
            "entryIndex": 1,
            "reason": "sourceChanged",
            "sizeBytes": 9_007_199_254_740_992_u64
        });

        assert!(serde_json::from_value::<ControlMessage>(encoded).is_err());
    }

    #[test]
    fn accessors_return_the_built_values() {
        let chunk_rejection = ChunkRejection::builder()
            .transfer_identifier("transfer-5".to_owned())
            .entry_index(1)
            .chunk_index(2)
            .reason(ChunkRejectionReason::WriteFailed)
            .build();
        let entry_restart = EntryRestart::builder()
            .transfer_identifier("transfer-5".to_owned())
            .entry_index(4)
            .reason(EntryRestartReason::EntryDigestMismatch)
            .modified_at_epoch_milliseconds(SafeJsonInteger::new(1_700_000_000_000).unwrap())
            .build();

        assert_eq!(chunk_rejection.transfer_identifier(), "transfer-5");
        assert_eq!(chunk_rejection.entry_index(), 1);
        assert_eq!(chunk_rejection.chunk_index(), 2);
        assert_eq!(chunk_rejection.reason(), ChunkRejectionReason::WriteFailed);
        assert_eq!(entry_restart.transfer_identifier(), "transfer-5");
        assert_eq!(entry_restart.entry_index(), 4);
        assert_eq!(entry_restart.reason(), EntryRestartReason::EntryDigestMismatch);
        assert_eq!(entry_restart.size_bytes(), None);
        assert_eq!(
            entry_restart.modified_at_epoch_milliseconds().map(SafeJsonInteger::get),
            Some(1_700_000_000_000)
        );
    }
}
