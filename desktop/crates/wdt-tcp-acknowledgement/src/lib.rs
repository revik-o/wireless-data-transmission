mod acknowledgement_error;
#[cfg(any(test, target_os = "windows"))]
mod send_progress;
#[cfg(target_os = "windows")]
mod windows_send_progress_query;

pub use acknowledgement_error::AcknowledgementError;
#[cfg(target_os = "windows")]
pub use windows_send_progress_query::is_everything_acknowledged;
