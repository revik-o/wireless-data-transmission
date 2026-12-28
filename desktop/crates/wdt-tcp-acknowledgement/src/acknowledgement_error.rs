use std::io;

#[derive(Debug, thiserror::Error)]
pub enum AcknowledgementError {
    #[error("the system did not tell how far sending has come: {0}")]
    CallFailed(#[from] io::Error),
    #[error("the system answered with {0} bytes")]
    UnexpectedAnswerLength(u32),
}
