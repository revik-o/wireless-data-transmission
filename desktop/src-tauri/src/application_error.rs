use wdt_ipc_contract::CommandFailure;
use wdt_platform_clock::ClockReadingError;

#[derive(Debug, thiserror::Error)]
pub enum ApplicationError {
    #[error("the settings file could not be written: {0}")]
    SettingsWrite(#[source] std::io::Error),
    #[error("the settings could not be encoded: {0}")]
    SettingsEncode(#[source] serde_json::Error),
    #[error("the startup trace file could not be opened: {0}")]
    StartupTraceOpen(#[source] std::io::Error),
    #[error("the startup trace path was refused: {reason}")]
    StartupTraceRefused { reason: &'static str },
    #[error("a startup mark could not be written to the trace file: {0}")]
    StartupTraceWrite(#[source] std::io::Error),
    #[error("a startup trace entry could not be encoded: {0}")]
    StartupTraceEncode(#[source] serde_json::Error),
    #[error("the monotonic clock could not be read: {0}")]
    MonotonicClock(#[from] ClockReadingError),
    #[error("the node failed to start with the code {error_code}")]
    NodeStartFailed { error_code: String },
    #[error("the progress channel is closed: {0}")]
    ProgressChannelClosed(#[source] tauri::Error),
    #[error("the window runtime failed: {0}")]
    Runtime(#[from] tauri::Error),
    #[error("the log output could not be installed: {0}")]
    LoggingInstall(String),
    #[error("a value broke the IPC contract: {0}")]
    ContractViolation(String),
}

impl ApplicationError {
    pub fn error_code(&self) -> String {
        match self {
            Self::NodeStartFailed { error_code } => error_code.clone(),
            Self::SettingsWrite(_) | Self::SettingsEncode(_) => "settingsWriteFailed".to_owned(),
            Self::StartupTraceOpen(_)
            | Self::StartupTraceRefused { .. }
            | Self::StartupTraceWrite(_)
            | Self::StartupTraceEncode(_) => "startupTraceFailed".to_owned(),
            Self::MonotonicClock(_) => "monotonicClockFailed".to_owned(),
            Self::ProgressChannelClosed(_) => "progressChannelClosed".to_owned(),
            Self::Runtime(_) => "runtimeFailed".to_owned(),
            Self::LoggingInstall(_) => "loggingInstallFailed".to_owned(),
            Self::ContractViolation(_) => "contractViolation".to_owned(),
        }
    }
}

impl From<ApplicationError> for CommandFailure {
    fn from(failure: ApplicationError) -> Self {
        Self::new(failure.error_code(), failure.to_string())
    }
}

#[cfg(test)]
mod tests {
    use wdt_ipc_contract::CommandFailure;

    use super::ApplicationError;

    #[test]
    fn a_node_start_failure_keeps_its_own_code_in_the_command_failure() {
        let failure = CommandFailure::from(ApplicationError::NodeStartFailed {
            error_code: "diskFull".to_owned(),
        });

        assert_eq!(failure.error_code(), "diskFull");
        assert!(failure.detail().contains("diskFull"));
    }

    #[test]
    fn a_closed_progress_channel_has_a_stable_code() {
        let failure = ApplicationError::ProgressChannelClosed(tauri::Error::WebviewNotFound);

        assert_eq!(failure.error_code(), "progressChannelClosed");
    }
}
