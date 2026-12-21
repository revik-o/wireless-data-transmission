use std::collections::HashMap;

use zbus::proxy;
use zbus::{OwnedObjectPath, OwnedVariant};

#[proxy(
    interface = "org.ofono.Manager",
    default_service = "org.pipewire.Telephony",
    default_path = "/org/pipewire/Telephony"
)]
pub(crate) trait OfonoManager {
    fn get_modems(&self) -> zbus::Result<HashMap<OwnedObjectPath, HashMap<String, OwnedVariant>>>;
}

#[proxy(
    interface = "org.pipewire.Telephony.Call1",
    default_service = "org.pipewire.Telephony"
)]
pub(crate) trait TelephonyCall {
    fn answer(&self) -> zbus::Result<()>;
    fn hangup(&self) -> zbus::Result<()>;
}

pub(crate) async fn list_modem_paths(
    connection: &zbus::Connection,
) -> zbus::Result<Vec<OwnedObjectPath>> {
    let modems = OfonoManagerProxy::new(connection)
        .await?
        .get_modems()
        .await?;
    Ok(crate::object_paths::sorted(modems.into_keys().collect()))
}
