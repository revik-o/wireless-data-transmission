use wdt_ipc_contract::{SafeUnsignedInteger, TransferProgressMessage};

use crate::ApplicationError;

pub struct StandInTransferProgress;

impl StandInTransferProgress {
    pub const TOTAL_BYTES: u64 = 4_000;
    pub const STEP_BYTES: u64 = 1_000;
    pub const SPEED_BYTES_PER_SECOND: u64 = 500;

    pub fn messages(transfer_identifier: &str) -> Result<Vec<TransferProgressMessage>, ApplicationError> {
        (0..=Self::TOTAL_BYTES / Self::STEP_BYTES)
            .map(|step| {
                Ok(TransferProgressMessage::builder()
                    .transfer_identifier(transfer_identifier.to_owned())
                    .transferred_bytes(integer(step * Self::STEP_BYTES)?)
                    .total_bytes(integer(Self::TOTAL_BYTES)?)
                    .speed_bytes_per_second(integer(Self::SPEED_BYTES_PER_SECOND)?)
                    .build())
            })
            .collect()
    }
}

fn integer(value: u64) -> Result<SafeUnsignedInteger, ApplicationError> {
    SafeUnsignedInteger::new(value).map_err(|failure| ApplicationError::ContractViolation(failure.to_string()))
}

#[cfg(test)]
mod tests {
    use super::StandInTransferProgress;

    #[test]
    fn the_stand_in_counts_from_zero_to_the_total_in_equal_steps() {
        let messages = StandInTransferProgress::messages("stand-in").unwrap();

        let transferred: Vec<u64> = messages
            .iter()
            .map(|message| message.transferred_bytes().get())
            .collect();
        assert_eq!(transferred, [0, 1_000, 2_000, 3_000, 4_000]);
        assert!(messages.iter().all(|message| message.total_bytes().get() == 4_000));
        assert!(
            messages
                .iter()
                .all(|message| message.transfer_identifier() == "stand-in")
        );
    }
}
