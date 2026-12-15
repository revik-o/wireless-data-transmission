use crate::ClockReadingError;

#[cfg(target_os = "linux")]
use crate::linux_clock_reading::read_monotonic_nanoseconds;
#[cfg(target_os = "windows")]
use crate::windows_clock_reading::read_monotonic_nanoseconds;

#[derive(Clone, Copy, Debug, Default)]
pub struct SystemMonotonicClock;

impl SystemMonotonicClock {
    pub fn now_nanoseconds(&self) -> Result<u64, ClockReadingError> {
        read_monotonic_nanoseconds()
    }
}

#[cfg(test)]
mod tests {
    use super::SystemMonotonicClock;

    #[test]
    fn consecutive_readings_never_go_backwards() {
        let clock = SystemMonotonicClock;

        let first = clock.now_nanoseconds().unwrap();
        let second = clock.now_nanoseconds().unwrap();

        assert!(second >= first);
        assert!(first > 0);
    }

    #[test]
    fn a_sleep_of_two_hundred_milliseconds_advances_the_clock_by_most_of_the_sleep_and_far_from_too_much() {
        let clock = SystemMonotonicClock;
        let before = clock.now_nanoseconds().unwrap();

        std::thread::sleep(std::time::Duration::from_millis(200));
        let advance = clock.now_nanoseconds().unwrap() - before;

        assert!(advance >= 150_000_000);
        assert!(advance < 10_000_000_000);
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn the_linux_reading_is_never_more_than_one_second_above_the_proc_uptime_file_read_after_the_reading() {
        let reading_seconds = SystemMonotonicClock.now_nanoseconds().unwrap() / 1_000_000_000;
        let uptime_text = std::fs::read_to_string("/proc/uptime").unwrap();
        let uptime_seconds: u64 = uptime_text
            .split_whitespace()
            .next()
            .and_then(|field| field.split('.').next())
            .unwrap()
            .parse()
            .unwrap();

        assert!(reading_seconds <= uptime_seconds + 1);
    }
}
