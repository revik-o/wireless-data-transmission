use zbus::fdo::DBusProxy;

use crate::names::SERVICE_NAME;

pub(crate) async fn current_owner(bus: &DBusProxy<'_>) -> zbus::Result<Option<String>> {
    match bus.get_name_owner(SERVICE_NAME.try_into()?).await {
        Ok(owner) => Ok(Some(owner.to_string())),
        Err(zbus::fdo::Error::NameHasNoOwner(_)) => Ok(None),
        Err(failure) => Err(failure.into()),
    }
}
