use rustix::time::{ClockId, clock_gettime};

use crate::ClockReadingError;

pub(crate) fn read_monotonic_nanoseconds() -> Result<u64, ClockReadingError> {
    let timespec = clock_gettime(ClockId::Monotonic);
    let seconds = u64::try_from(timespec.tv_sec).map_err(|_| ClockReadingError::NegativeReading)?;
    let nanoseconds = u64::try_from(timespec.tv_nsec).map_err(|_| ClockReadingError::NegativeReading)?;
    Ok(seconds
        .saturating_mul(NANOSECONDS_PER_SECOND)
        .saturating_add(nanoseconds))
}

const NANOSECONDS_PER_SECOND: u64 = 1_000_000_000;
