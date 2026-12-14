#[derive(Debug, PartialEq, Eq, thiserror::Error)]
pub enum ProtocolError {
    #[error("{value} exceeds the largest integer that protocol JSON allows ({maximum})")]
    IntegerExceedsSafeRange { value: u64, maximum: u64 },
}
