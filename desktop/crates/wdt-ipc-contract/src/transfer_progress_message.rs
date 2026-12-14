use serde::{Deserialize, Serialize};
use specta::Type;

use crate::SafeUnsignedInteger;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, Type, bon::Builder)]
#[serde(rename_all = "camelCase")]
pub struct TransferProgressMessage {
    transfer_identifier: String,
    transferred_bytes: SafeUnsignedInteger,
    total_bytes: SafeUnsignedInteger,
    speed_bytes_per_second: SafeUnsignedInteger,
}

impl TransferProgressMessage {
    pub fn transfer_identifier(&self) -> &str {
        &self.transfer_identifier
    }

    pub fn transferred_bytes(&self) -> SafeUnsignedInteger {
        self.transferred_bytes
    }

    pub fn total_bytes(&self) -> SafeUnsignedInteger {
        self.total_bytes
    }

    pub fn speed_bytes_per_second(&self) -> SafeUnsignedInteger {
        self.speed_bytes_per_second
    }
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::TransferProgressMessage;
    use crate::SafeUnsignedInteger;

    #[test]
    fn channel_message_serializes_every_counter_as_a_number() {
        let message = TransferProgressMessage::builder()
            .transfer_identifier("transfer-4".to_owned())
            .transferred_bytes(SafeUnsignedInteger::new(1_000).unwrap())
            .total_bytes(SafeUnsignedInteger::new(5_000).unwrap())
            .speed_bytes_per_second(SafeUnsignedInteger::new(250).unwrap())
            .build();

        let encoded = serde_json::to_value(&message).unwrap();

        assert_eq!(
            encoded,
            json!({
                "transferIdentifier": "transfer-4",
                "transferredBytes": 1000,
                "totalBytes": 5000,
                "speedBytesPerSecond": 250
            })
        );
        assert_eq!(message.transfer_identifier(), "transfer-4");
        assert_eq!(message.transferred_bytes().get(), 1_000);
        assert_eq!(message.total_bytes().get(), 5_000);
        assert_eq!(message.speed_bytes_per_second().get(), 250);
    }
}
