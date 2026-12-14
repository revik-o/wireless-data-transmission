#[derive(Debug, PartialEq, Eq, thiserror::Error)]
pub enum TelephonyError {
    #[error("call control is not supported on this platform")]
    Unsupported,
}
