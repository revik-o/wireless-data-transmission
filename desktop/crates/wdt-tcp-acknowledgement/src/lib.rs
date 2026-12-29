mod acknowledgement_error;
#[cfg(all(target_os = "windows", feature = "test-support"))]
mod connection_counters;
#[cfg(any(test, target_os = "windows"))]
mod send_progress;
#[cfg(target_os = "windows")]
mod windows_send_progress_query;

pub use acknowledgement_error::AcknowledgementError;
#[cfg(all(target_os = "windows", feature = "test-support"))]
pub use connection_counters::ConnectionCounters;
#[cfg(target_os = "windows")]
pub use windows_send_progress_query::is_everything_acknowledged;
#[cfg(all(target_os = "windows", feature = "test-support"))]
pub use windows_send_progress_query::read_connection_counters;
