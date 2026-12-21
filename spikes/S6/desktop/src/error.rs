#[derive(Debug, thiserror::Error)]
pub enum WindowChromeError {
    #[error("settings portal call failed: {0}")]
    SettingsPortal(String),
    #[error("settings portal value has an unexpected type: {0}")]
    UnexpectedPortalValue(String),
    #[error("native window call failed: {0}")]
    NativeWindow(String),
    #[error("measurement log failed: {0}")]
    MeasurementLog(#[from] std::io::Error),
}

impl serde::Serialize for WindowChromeError {
    fn serialize<S: serde::Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        serializer.serialize_str(&self.to_string())
    }
}
