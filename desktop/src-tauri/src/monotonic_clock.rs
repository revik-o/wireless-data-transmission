use wdt_platform_clock::{ClockReadingError, SystemMonotonicClock};

pub trait MonotonicClock: Send + Sync {
    fn now_nanoseconds(&self) -> Result<u64, ClockReadingError>;
}

impl MonotonicClock for SystemMonotonicClock {
    fn now_nanoseconds(&self) -> Result<u64, ClockReadingError> {
        SystemMonotonicClock::now_nanoseconds(self)
    }
}
