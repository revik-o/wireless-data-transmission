use crate::error::SpikeError;

const CLOCK_TICKS_PER_SECOND: u64 = 100;
const MILLISECONDS_PER_SECOND: u64 = 1000;
const USER_TIME_FIELD_AFTER_COMMAND: usize = 11;
const SYSTEM_TIME_FIELD_AFTER_COMMAND: usize = 12;

#[derive(Clone, Copy, Debug)]
pub struct CpuUsage {
    user_ticks: u64,
    system_ticks: u64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct CpuMilliseconds {
    pub user: u64,
    pub system: u64,
}

impl CpuUsage {
    pub fn sample() -> Result<Self, SpikeError> {
        let statistics = std::fs::read_to_string("/proc/self/stat")?;
        Self::parse(&statistics)
    }

    pub fn parse(statistics: &str) -> Result<Self, SpikeError> {
        let after_command = statistics
            .rsplit_once(')')
            .map(|(_, rest)| rest)
            .ok_or(SpikeError::UnreadableProcessStatistics)?;
        let fields: Vec<&str> = after_command.split_whitespace().collect();
        let read = |index: usize| -> Result<u64, SpikeError> {
            fields
                .get(index)
                .and_then(|field| field.parse().ok())
                .ok_or(SpikeError::UnreadableProcessStatistics)
        };
        Ok(Self {
            user_ticks: read(USER_TIME_FIELD_AFTER_COMMAND)?,
            system_ticks: read(SYSTEM_TIME_FIELD_AFTER_COMMAND)?,
        })
    }

    pub fn since(&self, earlier: &CpuUsage) -> CpuMilliseconds {
        let to_milliseconds = |ticks: u64| ticks * MILLISECONDS_PER_SECOND / CLOCK_TICKS_PER_SECOND;
        CpuMilliseconds {
            user: to_milliseconds(self.user_ticks.saturating_sub(earlier.user_ticks)),
            system: to_milliseconds(self.system_ticks.saturating_sub(earlier.system_ticks)),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_a_status_line_with_spaces_and_parentheses_in_the_command() {
        let line =
            "1234 (s3 (peer) x) S 1 1234 1234 0 -1 4194304 100 0 0 0 250 75 0 0 20 0 3 0 1 2 3";

        let usage = CpuUsage::parse(line).unwrap();

        assert_eq!(usage.user_ticks, 250);
        assert_eq!(usage.system_ticks, 75);
    }

    #[test]
    fn converts_ticks_to_milliseconds() {
        let earlier = CpuUsage {
            user_ticks: 10,
            system_ticks: 0,
        };
        let later = CpuUsage {
            user_ticks: 35,
            system_ticks: 4,
        };

        assert_eq!(
            later.since(&earlier),
            CpuMilliseconds {
                user: 250,
                system: 40
            }
        );
    }

    #[test]
    fn samples_the_running_process() {
        assert!(CpuUsage::sample().is_ok());
    }
}
