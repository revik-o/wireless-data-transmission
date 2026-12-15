use tauri::{App, Runtime};

use crate::MonitorBounds;

pub struct MonitorListing;

impl MonitorListing {
    pub fn of<RuntimeKind: Runtime>(application: &App<RuntimeKind>) -> Vec<MonitorBounds> {
        match application.available_monitors() {
            Ok(monitors) => monitors.iter().map(MonitorBounds::from_monitor).collect(),
            Err(failure) => {
                tracing::warn!(%failure, "the monitors could not be listed, the window will be centered");
                Vec::new()
            }
        }
    }
}
