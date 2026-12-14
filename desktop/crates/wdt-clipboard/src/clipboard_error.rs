#[derive(Debug, thiserror::Error)]
pub enum ClipboardError {
    #[error("the system clipboard is unavailable")]
    Unavailable,
}
