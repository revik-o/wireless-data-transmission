use futures_lite::StreamExt;
use futures_lite::future::block_on;
use zbus::{Connection, OwnedVariant, Proxy, Variant};

use crate::error::WindowChromeError;

const PORTAL_DESTINATION: &str = "org.freedesktop.portal.Desktop";
const PORTAL_PATH: &str = "/org/freedesktop/portal/desktop";
const SETTINGS_INTERFACE: &str = "org.freedesktop.portal.Settings";
pub const APPEARANCE_NAMESPACE: &str = "org.freedesktop.appearance";
pub const BUTTON_PLACEMENT_KEY: &str = "button-placement";
pub const WINDOW_MANAGER_NAMESPACE: &str = "org.gnome.desktop.wm.preferences";
pub const BUTTON_LAYOUT_KEY: &str = "button-layout";
pub const DOUBLE_CLICK_KEY: &str = "action-double-click-titlebar";

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SettingChange {
    pub namespace: String,
    pub key: String,
}

pub struct SettingsPortal {
    connection: Connection,
}

fn portal_failure(failure: impl std::fmt::Display) -> WindowChromeError {
    WindowChromeError::SettingsPortal(failure.to_string())
}

fn unexpected_value(failure: impl std::fmt::Display) -> WindowChromeError {
    WindowChromeError::UnexpectedPortalValue(failure.to_string())
}

impl SettingsPortal {
    pub fn connect() -> Result<SettingsPortal, WindowChromeError> {
        let connection = block_on(Connection::session()).map_err(portal_failure)?;
        Ok(SettingsPortal { connection })
    }

    async fn proxy(&self) -> Result<Proxy<'_>, WindowChromeError> {
        Proxy::new(
            &self.connection,
            PORTAL_DESTINATION,
            PORTAL_PATH,
            SETTINGS_INTERFACE,
        )
        .await
        .map_err(portal_failure)
    }

    async fn read_one(
        &self,
        namespace: &str,
        key: &str,
    ) -> Result<OwnedVariant, WindowChromeError> {
        self.proxy()
            .await?
            .call("ReadOne", &(namespace, key))
            .await
            .map_err(portal_failure)
    }

    pub fn read_button_placement(&self) -> Result<(Vec<String>, Vec<String>), WindowChromeError> {
        let value = block_on(self.read_one(APPEARANCE_NAMESPACE, BUTTON_PLACEMENT_KEY))?;
        Variant::clone(&value)
            .downcast::<(Vec<String>, Vec<String>)>()
            .map_err(unexpected_value)
    }

    pub fn read_string(&self, namespace: &str, key: &str) -> Result<String, WindowChromeError> {
        let value = block_on(self.read_one(namespace, key))?;
        Variant::clone(&value)
            .downcast::<String>()
            .map_err(unexpected_value)
    }

    pub fn wait_for_setting_changes(
        &self,
        mut on_change: impl FnMut(SettingChange),
    ) -> Result<(), WindowChromeError> {
        block_on(async {
            let proxy = self.proxy().await?;
            let mut signals = proxy
                .receive_signal("SettingChanged")
                .await
                .map_err(portal_failure)?;
            while let Some(signal) = signals.next().await {
                if let Ok((namespace, key, _value)) = signal
                    .body()
                    .deserialize::<(String, String, OwnedVariant)>()
                {
                    on_change(SettingChange { namespace, key });
                }
            }
            Ok(())
        })
    }
}
