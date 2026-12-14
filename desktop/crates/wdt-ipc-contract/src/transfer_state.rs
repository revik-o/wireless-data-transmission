use serde::{Deserialize, Serialize};
use specta::Type;

use crate::SafeUnsignedInteger;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, Type)]
#[serde(tag = "type", rename_all = "camelCase", rename_all_fields = "camelCase")]
pub enum TransferState {
    Queued,
    InProgress {
        transferred_bytes: SafeUnsignedInteger,
        total_bytes: SafeUnsignedInteger,
    },
    Completed,
    Failed {
        error_code: String,
    },
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::TransferState;
    use crate::SafeUnsignedInteger;

    #[test]
    fn struct_variant_fields_are_camel_case_on_the_wire() {
        let state = TransferState::InProgress {
            transferred_bytes: SafeUnsignedInteger::new(10).unwrap(),
            total_bytes: SafeUnsignedInteger::new(20).unwrap(),
        };

        let encoded = serde_json::to_value(&state).unwrap();

        assert_eq!(
            encoded,
            json!({"type": "inProgress", "transferredBytes": 10, "totalBytes": 20})
        );
    }

    #[test]
    fn unit_and_failed_variants_use_the_type_discriminator() {
        assert_eq!(
            serde_json::to_value(TransferState::Queued).unwrap(),
            json!({"type": "queued"})
        );
        assert_eq!(
            serde_json::to_value(TransferState::Failed {
                error_code: "diskFull".to_owned()
            })
            .unwrap(),
            json!({"type": "failed", "errorCode": "diskFull"})
        );
    }
}
