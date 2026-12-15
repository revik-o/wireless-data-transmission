use crate::{ProductName, StartupStall};

pub struct StartupStallText;

impl StartupStallText {
    pub const TITLE: &'static str = ProductName::DISPLAY_NAME;
    pub const WAIT_LABEL: &'static str = "Wait";
    pub const QUIT_LABEL: &'static str = "Quit";

    pub fn message_for(stall: &StartupStall) -> String {
        match stall {
            StartupStall::FrontendFailed { error_message } => {
                format!("The window could not start: {}", error_message.as_text())
            }
            StartupStall::TimedOut {
                is_backend_still_starting: true,
                has_frontend_reported: false,
            } => "The application has not finished starting. Neither the background service nor the window is ready."
                .to_owned(),
            StartupStall::TimedOut {
                is_backend_still_starting: true,
                has_frontend_reported: true,
            } => "The background service is still starting.".to_owned(),
            StartupStall::TimedOut {
                is_backend_still_starting: false,
                has_frontend_reported: _,
            } => "The window has not finished loading.".to_owned(),
        }
    }
}

#[cfg(test)]
mod tests {
    use wdt_ipc_contract::DiagnosticText;

    use super::StartupStallText;
    use crate::StartupStall;

    #[test]
    fn each_stall_has_its_own_message() {
        let messages = [
            StartupStallText::message_for(&StartupStall::FrontendFailed {
                error_message: DiagnosticText::new("boom"),
            }),
            StartupStallText::message_for(&StartupStall::TimedOut {
                is_backend_still_starting: true,
                has_frontend_reported: false,
            }),
            StartupStallText::message_for(&StartupStall::TimedOut {
                is_backend_still_starting: true,
                has_frontend_reported: true,
            }),
            StartupStallText::message_for(&StartupStall::TimedOut {
                is_backend_still_starting: false,
                has_frontend_reported: false,
            }),
        ];

        let mut distinct = messages.to_vec();
        distinct.sort();
        distinct.dedup();
        assert_eq!(distinct.len(), messages.len());
        assert!(messages[0].contains("boom"));
    }
}
