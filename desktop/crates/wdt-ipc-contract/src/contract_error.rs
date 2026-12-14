#[derive(Debug, thiserror::Error)]
pub enum ContractError {
    #[error(transparent)]
    Protocol(#[from] wdt_protocol::ProtocolError),
    #[error("typescript export failed: {0}")]
    Export(#[from] specta_typescript::Error),
    #[error("writing the bindings file failed: {0}")]
    Write(#[from] std::io::Error),
}
