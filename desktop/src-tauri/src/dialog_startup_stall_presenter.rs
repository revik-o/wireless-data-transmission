use tauri::{AppHandle, Runtime};
use tauri_plugin_dialog::{DialogExt, MessageDialogButtons, MessageDialogKind, MessageDialogResult};
use tokio::sync::oneshot;

use crate::{StartupStall, StartupStallChoice, StartupStallPresenter, StartupStallText};

pub struct DialogStartupStallPresenter<RuntimeKind: Runtime> {
    application: AppHandle<RuntimeKind>,
}

impl<RuntimeKind: Runtime> DialogStartupStallPresenter<RuntimeKind> {
    pub fn new(application: AppHandle<RuntimeKind>) -> Self {
        Self { application }
    }

    fn choice_for(result: MessageDialogResult) -> StartupStallChoice {
        match result {
            MessageDialogResult::Custom(label) => StartupStallChoice::from_pressed_label(&label),
            MessageDialogResult::Ok
            | MessageDialogResult::Yes
            | MessageDialogResult::No
            | MessageDialogResult::Cancel => StartupStallChoice::Quit,
        }
    }
}

impl<RuntimeKind: Runtime> StartupStallPresenter for DialogStartupStallPresenter<RuntimeKind> {
    async fn present(&self, stall: &StartupStall) -> StartupStallChoice {
        let (answer_sender, answer_receiver) = oneshot::channel();
        let allows_waiting = stall.allows_waiting();
        let message_dialog = self
            .application
            .dialog()
            .message(StartupStallText::message_for(stall))
            .title(StartupStallText::TITLE)
            .kind(MessageDialogKind::Error);
        let message_dialog = if allows_waiting {
            message_dialog.buttons(MessageDialogButtons::OkCancelCustom(
                StartupStallText::QUIT_LABEL.to_owned(),
                StartupStallText::WAIT_LABEL.to_owned(),
            ))
        } else {
            message_dialog.buttons(MessageDialogButtons::OkCustom(StartupStallText::QUIT_LABEL.to_owned()))
        };
        message_dialog.show_with_result(move |result| {
            let _ = answer_sender.send(Self::choice_for(result));
        });
        answer_receiver
            .await
            .unwrap_or_else(|_| StartupStallChoice::when_dialog_vanishes(allows_waiting))
    }
}
