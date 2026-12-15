use tracing_subscriber::EnvFilter;

use crate::ApplicationError;

pub struct Logging;

impl Logging {
    pub const DEFAULT_FILTER: &'static str = if cfg!(debug_assertions) {
        "warn,wdt_desktop=debug"
    } else {
        "warn,wdt_desktop=info"
    };

    pub fn install() -> Result<(), ApplicationError> {
        let filter = EnvFilter::try_from_default_env().unwrap_or_else(|_| EnvFilter::new(Self::DEFAULT_FILTER));
        tracing_subscriber::fmt()
            .with_env_filter(filter)
            .with_writer(std::io::stderr)
            .try_init()
            .map_err(|failure| ApplicationError::LoggingInstall(failure.to_string()))
    }
}
