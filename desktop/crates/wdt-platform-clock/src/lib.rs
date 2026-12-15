mod clock_reading_error;
mod system_monotonic_clock;
#[cfg(any(test, target_os = "windows"))]
mod tick_conversion;

#[cfg(target_os = "linux")]
mod linux_clock_reading;
#[cfg(target_os = "windows")]
mod windows_clock_reading;

pub use clock_reading_error::ClockReadingError;
pub use system_monotonic_clock::SystemMonotonicClock;
