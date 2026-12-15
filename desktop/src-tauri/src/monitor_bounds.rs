use tauri::Monitor;

use crate::WindowPosition;

#[derive(Clone, Copy, Debug, PartialEq, Eq, bon::Builder)]
pub struct MonitorBounds {
    origin: WindowPosition,
    width_logical_pixels: u32,
    height_logical_pixels: u32,
}

impl MonitorBounds {
    pub fn from_monitor(monitor: &Monitor) -> Self {
        let scale_factor = monitor.scale_factor();
        let position = monitor.position().to_logical::<i32>(scale_factor);
        let size = monitor.size().to_logical::<u32>(scale_factor);
        Self::builder()
            .origin(WindowPosition {
                horizontal_logical_pixels: position.x,
                vertical_logical_pixels: position.y,
            })
            .width_logical_pixels(size.width)
            .height_logical_pixels(size.height)
            .build()
    }

    pub fn left_logical_pixels(&self) -> i64 {
        i64::from(self.origin.horizontal_logical_pixels)
    }

    pub fn top_logical_pixels(&self) -> i64 {
        i64::from(self.origin.vertical_logical_pixels)
    }

    pub fn right_logical_pixels(&self) -> i64 {
        self.left_logical_pixels() + i64::from(self.width_logical_pixels)
    }

    pub fn bottom_logical_pixels(&self) -> i64 {
        self.top_logical_pixels() + i64::from(self.height_logical_pixels)
    }
}
