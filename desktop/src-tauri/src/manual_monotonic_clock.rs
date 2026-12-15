use std::sync::atomic::{AtomicU64, Ordering};

use wdt_platform_clock::ClockReadingError;

use crate::MonotonicClock;

#[derive(Debug, Default)]
pub struct ManualMonotonicClock {
    nanoseconds: AtomicU64,
}

impl ManualMonotonicClock {
    pub fn starting_at(nanoseconds: u64) -> Self {
        Self {
            nanoseconds: AtomicU64::new(nanoseconds),
        }
    }

    pub fn advance_by(&self, nanoseconds: u64) {
        self.nanoseconds.fetch_add(nanoseconds, Ordering::SeqCst);
    }
}

impl MonotonicClock for ManualMonotonicClock {
    fn now_nanoseconds(&self) -> Result<u64, ClockReadingError> {
        Ok(self.nanoseconds.load(Ordering::SeqCst))
    }
}

#[cfg(test)]
mod tests {
    use super::ManualMonotonicClock;
    use crate::MonotonicClock;

    #[test]
    fn reports_the_start_value_and_every_advance() {
        let clock = ManualMonotonicClock::starting_at(1_000);

        clock.advance_by(250);

        assert_eq!(clock.now_nanoseconds().unwrap(), 1_250);
    }
}
