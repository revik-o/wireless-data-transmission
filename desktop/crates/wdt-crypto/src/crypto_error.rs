#[derive(Debug, thiserror::Error)]
pub enum CryptoError {
    #[error("noise protocol failure: {0}")]
    Noise(#[from] snow::Error),
}
