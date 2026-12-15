use tauri::ipc::Channel;
use wdt_ipc_contract::{CommandFailure, TransferProgressMessage};

use crate::{ApplicationError, StandInTransferProgress};

#[tauri::command]
pub async fn watch_transfer_progress(
    transfer_identifier: String,
    message_channel: Channel<TransferProgressMessage>,
) -> Result<(), CommandFailure> {
    for message in StandInTransferProgress::messages(&transfer_identifier)? {
        message_channel
            .send(message)
            .map_err(ApplicationError::ProgressChannelClosed)?;
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use std::sync::{Arc, Mutex};

    use tauri::ipc::{Channel, InvokeResponseBody};
    use wdt_ipc_contract::TransferProgressMessage;

    use super::watch_transfer_progress;

    #[tokio::test]
    async fn the_channel_receives_every_stand_in_message_and_the_command_completes() {
        let received: Arc<Mutex<Vec<TransferProgressMessage>>> = Arc::new(Mutex::new(Vec::new()));
        let sink = received.clone();
        let message_channel = Channel::<TransferProgressMessage>::new(move |body| {
            if let InvokeResponseBody::Json(text) = body {
                sink.lock().unwrap().push(serde_json::from_str(&text).unwrap());
            }
            Ok(())
        });

        let outcome = watch_transfer_progress("transfer-7".to_owned(), message_channel).await;

        assert!(outcome.is_ok());
        let messages = received.lock().unwrap();
        assert_eq!(messages.len(), 5);
        assert_eq!(messages[0].transferred_bytes().get(), 0);
        assert_eq!(messages[4].transferred_bytes().get(), messages[4].total_bytes().get());
        assert!(
            messages
                .iter()
                .all(|message| message.transfer_identifier() == "transfer-7")
        );
    }

    #[tokio::test]
    async fn a_closed_channel_makes_the_command_fail_with_a_stable_code() {
        let message_channel = Channel::<TransferProgressMessage>::new(|_body| Err(tauri::Error::WebviewNotFound));

        let outcome = watch_transfer_progress("transfer-7".to_owned(), message_channel).await;

        assert_eq!(outcome.unwrap_err().error_code(), "progressChannelClosed");
    }
}
