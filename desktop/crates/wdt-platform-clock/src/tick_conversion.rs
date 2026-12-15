use crate::ClockReadingError;

const NANOSECONDS_PER_SECOND: u128 = 1_000_000_000;

pub fn ticks_to_nanoseconds(ticks: u64, ticks_per_second: u64) -> Result<u64, ClockReadingError> {
    if ticks_per_second == 0 {
        return Err(ClockReadingError::ZeroFrequency);
    }
    let nanoseconds = u128::from(ticks) * NANOSECONDS_PER_SECOND / u128::from(ticks_per_second);
    u64::try_from(nanoseconds).map_err(|_| ClockReadingError::OutOfRange)
}

#[cfg(test)]
mod tests {
    use super::ticks_to_nanoseconds;
    use crate::ClockReadingError;

    #[test]
    fn ten_megahertz_ticks_are_one_hundred_nanoseconds_each() {
        assert_eq!(ticks_to_nanoseconds(25, 10_000_000).unwrap(), 2_500);
    }

    #[test]
    fn a_reading_that_overflows_sixty_four_bits_of_nanoseconds_is_out_of_range() {
        let outcome = ticks_to_nanoseconds(u64::MAX, 1);

        assert!(matches!(outcome, Err(ClockReadingError::OutOfRange)));
    }

    #[test]
    fn the_largest_reading_that_fits_converts_exactly() {
        assert_eq!(ticks_to_nanoseconds(u64::MAX, 1_000_000_000).unwrap(), u64::MAX);
    }

    #[test]
    fn a_zero_frequency_is_reported_and_never_divided_by() {
        assert!(matches!(
            ticks_to_nanoseconds(1, 0),
            Err(ClockReadingError::ZeroFrequency)
        ));
    }
}
