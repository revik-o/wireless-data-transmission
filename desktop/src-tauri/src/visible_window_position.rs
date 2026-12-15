use crate::{MonitorBounds, WindowGeometry, WindowPosition};

pub struct VisibleWindowPosition;

impl VisibleWindowPosition {
    pub const MINIMUM_VISIBLE_TOP_EDGE_LOGICAL_PIXELS: i64 = 100;

    pub fn of(geometry: &WindowGeometry, monitors: &[MonitorBounds]) -> Option<WindowPosition> {
        let position = geometry.position()?;
        let left = i64::from(position.horizontal_logical_pixels);
        let right = left + i64::from(geometry.width_logical_pixels());
        let top = i64::from(position.vertical_logical_pixels);
        let is_visible = monitors.iter().any(|monitor| {
            let top_edge_is_inside = (monitor.top_logical_pixels()..monitor.bottom_logical_pixels()).contains(&top);
            let overlap = right.min(monitor.right_logical_pixels()) - left.max(monitor.left_logical_pixels());
            top_edge_is_inside && overlap >= Self::MINIMUM_VISIBLE_TOP_EDGE_LOGICAL_PIXELS
        });
        is_visible.then_some(position)
    }
}

#[cfg(test)]
mod tests {
    use super::VisibleWindowPosition;
    use crate::{MonitorBounds, WindowGeometry, WindowPosition};

    fn monitor(left: i32, top: i32, width: u32, height: u32) -> MonitorBounds {
        MonitorBounds::builder()
            .origin(WindowPosition {
                horizontal_logical_pixels: left,
                vertical_logical_pixels: top,
            })
            .width_logical_pixels(width)
            .height_logical_pixels(height)
            .build()
    }

    fn geometry_at(horizontal: i32, vertical: i32) -> WindowGeometry {
        WindowGeometry::builder()
            .width_logical_pixels(1000)
            .height_logical_pixels(700)
            .position(WindowPosition {
                horizontal_logical_pixels: horizontal,
                vertical_logical_pixels: vertical,
            })
            .build()
    }

    fn primary() -> MonitorBounds {
        monitor(0, 0, 1920, 1080)
    }

    #[test]
    fn a_window_fully_on_the_monitor_keeps_its_position() {
        let geometry = geometry_at(100, 80);

        assert_eq!(VisibleWindowPosition::of(&geometry, &[primary()]), geometry.position());
    }

    #[test]
    fn a_window_without_a_saved_position_has_none() {
        assert_eq!(
            VisibleWindowPosition::of(&WindowGeometry::default(), &[primary()]),
            None
        );
    }

    #[test]
    fn a_window_left_of_every_monitor_is_not_visible() {
        assert_eq!(VisibleWindowPosition::of(&geometry_at(-1500, 80), &[primary()]), None);
    }

    #[test]
    fn a_window_right_of_every_monitor_is_not_visible() {
        assert_eq!(VisibleWindowPosition::of(&geometry_at(2000, 80), &[primary()]), None);
    }

    #[test]
    fn a_window_above_every_monitor_is_not_visible() {
        assert_eq!(VisibleWindowPosition::of(&geometry_at(100, -300), &[primary()]), None);
    }

    #[test]
    fn a_window_below_every_monitor_is_not_visible() {
        assert_eq!(VisibleWindowPosition::of(&geometry_at(100, 1080), &[primary()]), None);
    }

    #[test]
    fn a_window_with_exactly_one_hundred_pixels_of_its_top_edge_on_the_monitor_is_visible() {
        assert!(VisibleWindowPosition::of(&geometry_at(1820, 10), &[primary()]).is_some());
        assert!(VisibleWindowPosition::of(&geometry_at(-900, 10), &[primary()]).is_some());
    }

    #[test]
    fn a_window_with_ninety_nine_pixels_of_its_top_edge_on_the_monitor_is_not_visible() {
        assert_eq!(VisibleWindowPosition::of(&geometry_at(1821, 10), &[primary()]), None);
        assert_eq!(VisibleWindowPosition::of(&geometry_at(-901, 10), &[primary()]), None);
    }

    #[test]
    fn a_window_on_a_monitor_with_negative_coordinates_left_of_the_primary_is_visible() {
        let monitors = [monitor(-1280, -100, 1280, 1024), primary()];

        let geometry = geometry_at(-1200, 40);

        assert_eq!(VisibleWindowPosition::of(&geometry, &monitors), geometry.position());
    }

    #[test]
    fn a_window_saved_on_a_removed_second_monitor_is_not_visible() {
        let geometry = geometry_at(2200, 100);

        assert_eq!(VisibleWindowPosition::of(&geometry, &[primary()]), None);
        assert!(VisibleWindowPosition::of(&geometry, &[primary(), monitor(1920, 0, 1920, 1080)]).is_some());
    }

    #[test]
    fn a_window_across_two_monitors_is_visible_when_one_of_them_shows_enough_of_its_top_edge() {
        let monitors = [primary(), monitor(1920, 0, 1920, 1080)];

        assert!(VisibleWindowPosition::of(&geometry_at(1500, 50), &monitors).is_some());
        assert!(VisibleWindowPosition::of(&geometry_at(1000, 50), &monitors).is_some());
    }

    #[test]
    fn a_window_across_a_gap_between_two_monitors_is_not_visible_when_each_shows_less_than_enough() {
        let monitors = [monitor(0, 0, 500, 1080), monitor(1450, 0, 500, 1080)];

        assert_eq!(VisibleWindowPosition::of(&geometry_at(450, 50), &monitors), None);
    }

    #[test]
    fn a_top_edge_inside_the_gap_of_a_taller_neighbour_is_judged_per_monitor() {
        let monitors = [monitor(0, 0, 1920, 400), monitor(1920, 0, 1920, 1080)];

        assert_eq!(VisibleWindowPosition::of(&geometry_at(100, 600), &monitors), None);
    }

    #[test]
    fn monitors_that_cannot_be_listed_leave_no_visible_position() {
        assert_eq!(VisibleWindowPosition::of(&geometry_at(100, 80), &[]), None);
    }
}
