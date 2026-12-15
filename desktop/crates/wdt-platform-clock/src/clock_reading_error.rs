#[derive(Debug, thiserror::Error)]
pub enum ClockReadingError {
    #[error("the operating system clock returned a negative reading")]
    NegativeReading,
    #[error("the converted reading does not fit in 64 bits of nanoseconds")]
    OutOfRange,
    #[error("the operating system reports a performance counter frequency of zero")]
    ZeroFrequency,
    #[error("the operating system clock call reported a failure")]
    CallFailed,
}
