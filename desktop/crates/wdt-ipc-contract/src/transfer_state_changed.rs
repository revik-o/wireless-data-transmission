use serde::{Deserialize, Serialize};
use specta::Type;

use crate::TransferState;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, Type)]
#[serde(rename_all = "camelCase")]
pub struct TransferStateChanged {
    transfer_identifier: String,
    state: TransferState,
}

impl TransferStateChanged {
    pub fn new(transfer_identifier: String, state: TransferState) -> Self {
        Self {
            transfer_identifier,
            state,
        }
    }

    pub fn transfer_identifier(&self) -> &str {
        &self.transfer_identifier
    }

    pub fn state(&self) -> &TransferState {
        &self.state
    }
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::TransferStateChanged;
    use crate::TransferState;

    #[test]
    fn event_payload_nests_the_state_under_its_own_key() {
        let event = TransferStateChanged::new("transfer-9".to_owned(), TransferState::Completed);

        let encoded = serde_json::to_value(&event).unwrap();

        assert_eq!(
            encoded,
            json!({"transferIdentifier": "transfer-9", "state": {"type": "completed"}})
        );
    }
}
