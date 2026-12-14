use crate::ResizeBorderRegion;

#[derive(bon::Builder)]
#[expect(clippy::struct_field_names)]
pub struct ResizeBorderHitTest {
    window_width_physical_pixels: i32,
    window_height_physical_pixels: i32,
    border_thickness_physical_pixels: i32,
}

impl ResizeBorderHitTest {
    pub fn region_at(
        &self,
        horizontal_position_physical_pixels: i32,
        vertical_position_physical_pixels: i32,
    ) -> Option<ResizeBorderRegion> {
        let is_left = horizontal_position_physical_pixels < self.border_thickness_physical_pixels;
        let is_right = horizontal_position_physical_pixels
            >= self.window_width_physical_pixels - self.border_thickness_physical_pixels;
        let is_top = vertical_position_physical_pixels < self.border_thickness_physical_pixels;
        let is_bottom = vertical_position_physical_pixels
            >= self.window_height_physical_pixels - self.border_thickness_physical_pixels;

        match (is_top, is_bottom, is_left, is_right) {
            (true, _, true, _) => Some(ResizeBorderRegion::TopLeft),
            (true, _, _, true) => Some(ResizeBorderRegion::TopRight),
            (_, true, true, _) => Some(ResizeBorderRegion::BottomLeft),
            (_, true, _, true) => Some(ResizeBorderRegion::BottomRight),
            (true, ..) => Some(ResizeBorderRegion::Top),
            (_, true, ..) => Some(ResizeBorderRegion::Bottom),
            (_, _, true, _) => Some(ResizeBorderRegion::Left),
            (_, _, _, true) => Some(ResizeBorderRegion::Right),
            _ => None,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::ResizeBorderHitTest;
    use crate::ResizeBorderRegion;

    fn hit_test() -> ResizeBorderHitTest {
        ResizeBorderHitTest::builder()
            .window_width_physical_pixels(800)
            .window_height_physical_pixels(600)
            .border_thickness_physical_pixels(8)
            .build()
    }

    #[test]
    fn corners_win_over_edges() {
        assert_eq!(hit_test().region_at(2, 3), Some(ResizeBorderRegion::TopLeft));
        assert_eq!(hit_test().region_at(799, 599), Some(ResizeBorderRegion::BottomRight));
    }

    #[test]
    fn edges_are_reported_away_from_corners() {
        assert_eq!(hit_test().region_at(400, 0), Some(ResizeBorderRegion::Top));
        assert_eq!(hit_test().region_at(400, 599), Some(ResizeBorderRegion::Bottom));
        assert_eq!(hit_test().region_at(0, 300), Some(ResizeBorderRegion::Left));
        assert_eq!(hit_test().region_at(799, 300), Some(ResizeBorderRegion::Right));
    }

    #[test]
    fn interior_points_are_not_resize_regions() {
        assert_eq!(hit_test().region_at(400, 300), None);
    }
}
