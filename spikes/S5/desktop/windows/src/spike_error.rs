#[derive(Debug, thiserror::Error)]
pub enum SpikeError {
    #[error("the arguments are not a send request")]
    NotASendRequest,
    #[error("the send subcommand must be followed by --")]
    MissingEndOfFlags,
    #[error("no location was offered")]
    NoLocationOffered,
}
