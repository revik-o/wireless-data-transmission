use std::sync::OnceLock;

use windows_sys::Win32::System::Performance::{QueryPerformanceCounter, QueryPerformanceFrequency};

use crate::ClockReadingError;
use crate::tick_conversion::ticks_to_nanoseconds;

static TICKS_PER_SECOND: OnceLock<u64> = OnceLock::new();

pub(crate) fn read_monotonic_nanoseconds() -> Result<u64, ClockReadingError> {
    let ticks_per_second = ticks_per_second()?;
    let ticks = query_counter()?;
    ticks_to_nanoseconds(ticks, ticks_per_second)
}

fn ticks_per_second() -> Result<u64, ClockReadingError> {
    if let Some(ticks_per_second) = TICKS_PER_SECOND.get() {
        return Ok(*ticks_per_second);
    }
    let frequency = u64::try_from(query_frequency()?).map_err(|_| ClockReadingError::NegativeReading)?;
    if frequency == 0 {
        return Err(ClockReadingError::ZeroFrequency);
    }
    Ok(*TICKS_PER_SECOND.get_or_init(|| frequency))
}

#[expect(unsafe_code)]
fn query_counter() -> Result<u64, ClockReadingError> {
    let mut ticks = 0_i64;
    let succeeded = unsafe { QueryPerformanceCounter(&raw mut ticks) };
    if succeeded == 0 {
        return Err(ClockReadingError::CallFailed);
    }
    u64::try_from(ticks).map_err(|_| ClockReadingError::NegativeReading)
}

#[expect(unsafe_code)]
fn query_frequency() -> Result<i64, ClockReadingError> {
    let mut frequency = 0_i64;
    let succeeded = unsafe { QueryPerformanceFrequency(&raw mut frequency) };
    if succeeded == 0 {
        return Err(ClockReadingError::CallFailed);
    }
    Ok(frequency)
}
