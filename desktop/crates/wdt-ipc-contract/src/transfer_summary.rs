use serde::{Deserialize, Serialize};
use specta::Type;

use crate::SafeUnsignedInteger;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, Type, bon::Builder)]
#[serde(rename_all = "camelCase")]
pub struct TransferSummary {
    transfer_identifier: String,
    item_count: u32,
    total_bytes: SafeUnsignedInteger,
}

impl TransferSummary {
    pub fn transfer_identifier(&self) -> &str {
        &self.transfer_identifier
    }

    pub fn item_count(&self) -> u32 {
        self.item_count
    }

    pub fn total_bytes(&self) -> SafeUnsignedInteger {
        self.total_bytes
    }
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::TransferSummary;
    use crate::SafeUnsignedInteger;

    #[test]
    fn total_bytes_above_four_gibibytes_round_trips_as_a_json_number() {
        let total_bytes = SafeUnsignedInteger::new(6 * 1024 * 1024 * 1024).unwrap();
        let summary = TransferSummary::builder()
            .transfer_identifier("transfer-1".to_owned())
            .item_count(2)
            .total_bytes(total_bytes)
            .build();

        let encoded = serde_json::to_value(&summary).unwrap();
        let decoded: TransferSummary = serde_json::from_value(encoded.clone()).unwrap();

        assert_eq!(
            encoded,
            json!({"transferIdentifier": "transfer-1", "itemCount": 2, "totalBytes": 6_442_450_944_u64})
        );
        assert_eq!(decoded, summary);
        assert_eq!(decoded.total_bytes(), total_bytes);
        assert_eq!(decoded.item_count(), 2);
        assert_eq!(decoded.transfer_identifier(), "transfer-1");
    }

    #[test]
    fn decoding_a_total_above_the_safe_range_fails() {
        let outcome = serde_json::from_value::<TransferSummary>(
            json!({"transferIdentifier": "t", "itemCount": 1, "totalBytes": 9_007_199_254_740_992_u64}),
        );

        assert!(outcome.is_err());
    }
}
