use serde::{Deserialize, Serialize};
use specta::Type;

use crate::SafeUnsignedInteger;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize, Type)]
#[serde(rename_all = "camelCase")]
pub struct FirstContentfulPaintReport {
    paint_start_time_microseconds: SafeUnsignedInteger,
    reported_at_microseconds: SafeUnsignedInteger,
}

impl FirstContentfulPaintReport {
    pub fn new(
        paint_start_time_microseconds: SafeUnsignedInteger,
        reported_at_microseconds: SafeUnsignedInteger,
    ) -> Self {
        Self {
            paint_start_time_microseconds,
            reported_at_microseconds,
        }
    }

    pub fn paint_start_time_microseconds(&self) -> SafeUnsignedInteger {
        self.paint_start_time_microseconds
    }

    pub fn reported_at_microseconds(&self) -> SafeUnsignedInteger {
        self.reported_at_microseconds
    }

    pub fn microseconds_before_report(&self) -> u64 {
        self.reported_at_microseconds
            .get()
            .saturating_sub(self.paint_start_time_microseconds.get())
    }
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::FirstContentfulPaintReport;
    use crate::SafeUnsignedInteger;

    fn report(paint_start: u64, reported_at: u64) -> FirstContentfulPaintReport {
        FirstContentfulPaintReport::new(
            SafeUnsignedInteger::new(paint_start).unwrap(),
            SafeUnsignedInteger::new(reported_at).unwrap(),
        )
    }

    #[test]
    fn serializes_both_times_as_whole_microseconds() {
        let encoded = serde_json::to_value(report(57_000, 91_500)).unwrap();

        assert_eq!(
            encoded,
            json!({"paintStartTimeMicroseconds": 57000, "reportedAtMicroseconds": 91500})
        );
    }

    #[test]
    fn the_paint_lies_the_difference_before_the_report() {
        assert_eq!(report(57_000, 91_500).microseconds_before_report(), 34_500);
    }

    #[test]
    fn a_paint_reported_as_later_than_the_report_counts_as_zero_microseconds_before() {
        assert_eq!(report(100, 40).microseconds_before_report(), 0);
    }
}
