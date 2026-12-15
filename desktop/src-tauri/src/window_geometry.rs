use serde::{Deserialize, Serialize};

use crate::WindowPosition;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(rename_all = "camelCase", default)]
pub struct WindowGeometry {
    #[builder(default = WindowGeometry::DEFAULT_WIDTH_LOGICAL_PIXELS)]
    width_logical_pixels: u32,
    #[builder(default = WindowGeometry::DEFAULT_HEIGHT_LOGICAL_PIXELS)]
    height_logical_pixels: u32,
    #[serde(skip_serializing_if = "Option::is_none")]
    position: Option<WindowPosition>,
    #[builder(default)]
    is_maximized: bool,
}

impl WindowGeometry {
    pub const DEFAULT_WIDTH_LOGICAL_PIXELS: u32 = 1280;
    pub const DEFAULT_HEIGHT_LOGICAL_PIXELS: u32 = 800;
    pub const SMALLEST_PLAUSIBLE_EXTENT_LOGICAL_PIXELS: u32 = 200;
    pub const LARGEST_PLAUSIBLE_EXTENT_LOGICAL_PIXELS: u32 = 16_384;

    pub fn width_logical_pixels(&self) -> u32 {
        self.width_logical_pixels
    }

    pub fn height_logical_pixels(&self) -> u32 {
        self.height_logical_pixels
    }

    pub fn position(&self) -> Option<WindowPosition> {
        self.position
    }

    pub fn is_maximized(&self) -> bool {
        self.is_maximized
    }

    pub fn or_default_when_implausible(self) -> Self {
        let plausible_extent =
            Self::SMALLEST_PLAUSIBLE_EXTENT_LOGICAL_PIXELS..=Self::LARGEST_PLAUSIBLE_EXTENT_LOGICAL_PIXELS;
        if plausible_extent.contains(&self.width_logical_pixels)
            && plausible_extent.contains(&self.height_logical_pixels)
        {
            self
        } else {
            Self::default().with_maximized(self.is_maximized)
        }
    }

    pub fn with_maximized(self, is_maximized: bool) -> Self {
        Self { is_maximized, ..self }
    }

    pub fn after_close(
        self,
        is_maximized: bool,
        current_extent_logical_pixels: (u32, u32),
        current_position: Option<WindowPosition>,
    ) -> Self {
        if is_maximized {
            return self.with_maximized(true);
        }
        Self {
            width_logical_pixels: current_extent_logical_pixels.0,
            height_logical_pixels: current_extent_logical_pixels.1,
            position: current_position,
            is_maximized: false,
        }
        .or_default_when_implausible()
    }
}

impl Default for WindowGeometry {
    fn default() -> Self {
        Self::builder().build()
    }
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::WindowGeometry;
    use crate::WindowPosition;

    fn position(horizontal: i32, vertical: i32) -> WindowPosition {
        WindowPosition {
            horizontal_logical_pixels: horizontal,
            vertical_logical_pixels: vertical,
        }
    }

    #[test]
    fn the_default_is_the_reference_window_without_a_saved_position() {
        let geometry = WindowGeometry::default();

        assert_eq!(geometry.width_logical_pixels(), 1280);
        assert_eq!(geometry.height_logical_pixels(), 800);
        assert_eq!(geometry.position(), None);
        assert!(!geometry.is_maximized());
    }

    #[test]
    fn a_partial_json_object_keeps_defaults_for_the_missing_fields() {
        let geometry: WindowGeometry = serde_json::from_value(json!({"widthLogicalPixels": 900})).unwrap();

        assert_eq!(geometry.width_logical_pixels(), 900);
        assert_eq!(geometry.height_logical_pixels(), 800);
    }

    #[test]
    fn an_absent_position_is_omitted_from_the_json() {
        let encoded = serde_json::to_value(WindowGeometry::default()).unwrap();

        assert_eq!(
            encoded,
            json!({"widthLogicalPixels": 1280, "heightLogicalPixels": 800, "isMaximized": false})
        );
    }

    #[test]
    fn an_implausible_extent_falls_back_to_the_default_extent_and_keeps_the_maximized_flag() {
        let geometry = WindowGeometry::builder()
            .width_logical_pixels(0)
            .height_logical_pixels(40_000)
            .is_maximized(true)
            .build();

        let corrected = geometry.or_default_when_implausible();

        assert_eq!(corrected.width_logical_pixels(), 1280);
        assert_eq!(corrected.height_logical_pixels(), 800);
        assert!(corrected.is_maximized());
    }

    #[test]
    fn closing_a_normal_window_saves_its_extent_and_position() {
        let saved = WindowGeometry::default().after_close(false, (1000, 700), Some(position(30, 40)));

        assert_eq!(saved.width_logical_pixels(), 1000);
        assert_eq!(saved.height_logical_pixels(), 700);
        assert_eq!(saved.position(), Some(position(30, 40)));
        assert!(!saved.is_maximized());
    }

    #[test]
    fn a_position_the_platform_cannot_report_is_saved_as_absent_while_the_extent_is_saved() {
        let previous = WindowGeometry::builder().position(position(30, 40)).build();

        let saved = previous.after_close(false, (1000, 700), None);

        assert_eq!(saved.position(), None);
        assert_eq!(saved.width_logical_pixels(), 1000);
    }

    #[test]
    fn closing_a_maximized_window_keeps_the_previous_normal_extent() {
        let previous = WindowGeometry::builder()
            .width_logical_pixels(1000)
            .height_logical_pixels(700)
            .position(position(30, 40))
            .build();

        let saved = previous.after_close(true, (1920, 1080), Some(position(0, 0)));

        assert_eq!(saved.width_logical_pixels(), 1000);
        assert_eq!(saved.position(), Some(position(30, 40)));
        assert!(saved.is_maximized());
    }
}
