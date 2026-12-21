use std::path::Path;

use zbus::Connection;
use zbus::connection::Builder;

use crate::spike_error::SpikeError;

pub const PRIVATE_BUS_VARIABLE: &str = "S5_PRIVATE_BUS_ADDRESS";
const SESSION_BUS_VARIABLE: &str = "DBUS_SESSION_BUS_ADDRESS";

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct PrivateBusAddress(String);

impl PrivateBusAddress {
    pub fn from_environment() -> Option<Self> {
        let private = std::env::var(PRIVATE_BUS_VARIABLE).ok()?;
        let session = std::env::var(SESSION_BUS_VARIABLE).ok()?;
        (private == session && Self::is_inside_temporary_folder(&private)).then_some(Self(private))
    }

    fn is_inside_temporary_folder(address: &str) -> bool {
        address
            .strip_prefix("unix:path=")
            .map(Path::new)
            .is_some_and(|socket| socket.starts_with(std::env::temp_dir()))
    }

    pub async fn connect(&self) -> Result<Connection, SpikeError> {
        Ok(Builder::address(self.0.as_str()).build().await?)
    }

    pub fn connection_builder(&self) -> Builder<'static> {
        Builder::address(self.0.as_str())
    }
}

#[cfg(test)]
mod tests {
    use super::PrivateBusAddress;

    #[test]
    fn accepts_only_sockets_inside_the_temporary_folder() {
        let inside = format!(
            "unix:path={}/s5-runtime.x/bus",
            std::env::temp_dir().display()
        );

        assert!(PrivateBusAddress::is_inside_temporary_folder(&inside));
        assert!(!PrivateBusAddress::is_inside_temporary_folder(
            "unix:path=/run/user/1000/bus"
        ));
        assert!(!PrivateBusAddress::is_inside_temporary_folder(
            "tcp:host=localhost"
        ));
    }
}
