use crate::geometry::{Point, Rectangle};

pub const HIT_TEST_CLIENT: isize = 1;
pub const HIT_TEST_CAPTION: isize = 2;
pub const HIT_TEST_LEFT: isize = 10;
pub const HIT_TEST_RIGHT: isize = 11;
pub const HIT_TEST_TOP: isize = 12;
pub const HIT_TEST_TOP_LEFT: isize = 13;
pub const HIT_TEST_TOP_RIGHT: isize = 14;
pub const HIT_TEST_BOTTOM: isize = 15;
pub const HIT_TEST_BOTTOM_LEFT: isize = 16;
pub const HIT_TEST_BOTTOM_RIGHT: isize = 17;
pub const HIT_TEST_MAXIMIZE_BUTTON: isize = 9;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum HitTestOutcome {
    Client,
    Caption,
    MaximizeButton,
    Left,
    Right,
    Top,
    TopLeft,
    TopRight,
    Bottom,
    BottomLeft,
    BottomRight,
}

impl HitTestOutcome {
    pub fn windows_code(self) -> isize {
        match self {
            HitTestOutcome::Client => HIT_TEST_CLIENT,
            HitTestOutcome::Caption => HIT_TEST_CAPTION,
            HitTestOutcome::MaximizeButton => HIT_TEST_MAXIMIZE_BUTTON,
            HitTestOutcome::Left => HIT_TEST_LEFT,
            HitTestOutcome::Right => HIT_TEST_RIGHT,
            HitTestOutcome::Top => HIT_TEST_TOP,
            HitTestOutcome::TopLeft => HIT_TEST_TOP_LEFT,
            HitTestOutcome::TopRight => HIT_TEST_TOP_RIGHT,
            HitTestOutcome::Bottom => HIT_TEST_BOTTOM,
            HitTestOutcome::BottomLeft => HIT_TEST_BOTTOM_LEFT,
            HitTestOutcome::BottomRight => HIT_TEST_BOTTOM_RIGHT,
        }
    }
}

#[derive(Debug, Clone, bon::Builder)]
pub struct HitTestRequest {
    pub pointer: Point,
    pub window_width: f64,
    pub window_height: f64,
    pub scale_factor: f64,
    pub resize_border_thickness: f64,
    pub is_maximized: bool,
    pub maximize_button: Option<Rectangle>,
    #[builder(default)]
    pub drag_regions: Vec<Rectangle>,
}

pub fn hit_test(request: &HitTestRequest) -> HitTestOutcome {
    if !request.is_maximized
        && let Some(border_outcome) = resize_border_outcome(request)
    {
        return border_outcome;
    }
    let pointer_in_css_pixels = Point {
        horizontal: request.pointer.horizontal / request.scale_factor,
        vertical: request.pointer.vertical / request.scale_factor,
    };
    if request
        .maximize_button
        .is_some_and(|button| button.contains(pointer_in_css_pixels))
    {
        return HitTestOutcome::MaximizeButton;
    }
    if request
        .drag_regions
        .iter()
        .any(|region| region.contains(pointer_in_css_pixels))
    {
        return HitTestOutcome::Caption;
    }
    HitTestOutcome::Client
}

fn resize_border_outcome(request: &HitTestRequest) -> Option<HitTestOutcome> {
    let thickness = request.resize_border_thickness;
    let pointer = request.pointer;
    let is_outside = pointer.horizontal < 0.0
        || pointer.vertical < 0.0
        || pointer.horizontal >= request.window_width
        || pointer.vertical >= request.window_height;
    if is_outside {
        return None;
    }
    let is_left = pointer.horizontal < thickness;
    let is_right = pointer.horizontal >= request.window_width - thickness;
    let is_top = pointer.vertical < thickness;
    let is_bottom = pointer.vertical >= request.window_height - thickness;
    match (is_left, is_right, is_top, is_bottom) {
        (true, _, true, _) => Some(HitTestOutcome::TopLeft),
        (_, true, true, _) => Some(HitTestOutcome::TopRight),
        (true, _, _, true) => Some(HitTestOutcome::BottomLeft),
        (_, true, _, true) => Some(HitTestOutcome::BottomRight),
        (true, ..) => Some(HitTestOutcome::Left),
        (_, true, ..) => Some(HitTestOutcome::Right),
        (_, _, true, _) => Some(HitTestOutcome::Top),
        (_, _, _, true) => Some(HitTestOutcome::Bottom),
        _ => None,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const MAXIMIZE_BUTTON: Rectangle = Rectangle {
        left: 800.0,
        top: 0.0,
        width: 46.0,
        height: 32.0,
    };
    const TITLE_BAR: Rectangle = Rectangle {
        left: 0.0,
        top: 0.0,
        width: 1000.0,
        height: 32.0,
    };

    fn request_at(
        pointer_horizontal: f64,
        pointer_vertical: f64,
        scale_factor: f64,
        is_maximized: bool,
    ) -> HitTestRequest {
        HitTestRequest::builder()
            .pointer(Point {
                horizontal: pointer_horizontal,
                vertical: pointer_vertical,
            })
            .window_width(1000.0 * scale_factor)
            .window_height(600.0 * scale_factor)
            .scale_factor(scale_factor)
            .resize_border_thickness(6.0 * scale_factor)
            .is_maximized(is_maximized)
            .maximize_button(MAXIMIZE_BUTTON)
            .drag_regions(vec![TITLE_BAR])
            .build()
    }

    #[test]
    fn answers_maximize_button_inside_its_rectangle() {
        assert_eq!(
            hit_test(&request_at(820.0, 16.0, 1.0, false)),
            HitTestOutcome::MaximizeButton
        );
    }

    #[test]
    fn answers_caption_on_the_drag_region_outside_the_buttons() {
        assert_eq!(
            hit_test(&request_at(300.0, 16.0, 1.0, false)),
            HitTestOutcome::Caption
        );
    }

    #[test]
    fn answers_client_below_the_title_bar() {
        assert_eq!(
            hit_test(&request_at(300.0, 200.0, 1.0, false)),
            HitTestOutcome::Client
        );
    }

    #[test]
    fn answers_resize_codes_on_each_edge_and_corner() {
        let expectations = [
            (2.0, 300.0, HitTestOutcome::Left),
            (998.0, 300.0, HitTestOutcome::Right),
            (400.0, 2.0, HitTestOutcome::Top),
            (400.0, 598.0, HitTestOutcome::Bottom),
            (2.0, 2.0, HitTestOutcome::TopLeft),
            (998.0, 2.0, HitTestOutcome::TopRight),
            (2.0, 598.0, HitTestOutcome::BottomLeft),
            (998.0, 598.0, HitTestOutcome::BottomRight),
        ];
        for (pointer_horizontal, pointer_vertical, expected) in expectations {
            assert_eq!(
                hit_test(&request_at(
                    pointer_horizontal,
                    pointer_vertical,
                    1.0,
                    false
                )),
                expected,
                "{pointer_horizontal},{pointer_vertical}"
            );
        }
    }

    #[test]
    fn resize_border_wins_over_the_drag_region_at_the_top_edge() {
        assert_eq!(
            hit_test(&request_at(400.0, 3.0, 1.0, false)),
            HitTestOutcome::Top
        );
    }

    #[test]
    fn answers_no_resize_code_while_maximized() {
        assert_eq!(
            hit_test(&request_at(400.0, 3.0, 1.0, true)),
            HitTestOutcome::Caption
        );
        assert_eq!(
            hit_test(&request_at(2.0, 300.0, 1.0, true)),
            HitTestOutcome::Client
        );
    }

    #[test]
    fn converts_the_pointer_with_the_scale_factor_before_testing_css_rectangles() {
        assert_eq!(
            hit_test(&request_at(820.0 * 1.5, 16.0 * 1.5, 1.5, false)),
            HitTestOutcome::MaximizeButton
        );
        assert_eq!(
            hit_test(&request_at(820.0 * 2.0, 16.0 * 2.0, 2.0, false)),
            HitTestOutcome::MaximizeButton
        );
    }

    #[test]
    fn answers_the_maximize_button_and_its_neighbours_at_120_dpi() {
        let scale_factor = 1.25;
        assert_eq!(
            hit_test(&request_at(
                820.0 * scale_factor,
                16.0 * scale_factor,
                scale_factor,
                false
            )),
            HitTestOutcome::MaximizeButton
        );
        assert_eq!(
            hit_test(&request_at(
                846.0 * scale_factor,
                16.0 * scale_factor,
                scale_factor,
                false
            )),
            HitTestOutcome::Caption
        );
        assert_eq!(
            hit_test(&request_at(
                799.0 * scale_factor,
                16.0 * scale_factor,
                scale_factor,
                false
            )),
            HitTestOutcome::Caption
        );
    }

    #[test]
    fn the_first_pixel_beyond_the_button_at_150_percent_is_caption() {
        assert_eq!(
            hit_test(&request_at(846.0 * 1.5, 16.0 * 1.5, 1.5, false)),
            HitTestOutcome::Caption
        );
    }

    #[test]
    fn answers_client_when_the_pointer_is_outside_the_window() {
        assert_eq!(
            hit_test(&request_at(-5.0, 300.0, 1.0, false)),
            HitTestOutcome::Client
        );
    }

    #[test]
    fn answers_no_maximize_button_when_the_page_reported_none() {
        let request = HitTestRequest::builder()
            .pointer(Point {
                horizontal: 820.0,
                vertical: 16.0,
            })
            .window_width(1000.0)
            .window_height(600.0)
            .scale_factor(1.0)
            .resize_border_thickness(6.0)
            .is_maximized(false)
            .drag_regions(vec![TITLE_BAR])
            .build();
        assert_eq!(hit_test(&request), HitTestOutcome::Caption);
    }

    #[test]
    fn maps_every_outcome_to_the_windows_hit_test_code() {
        assert_eq!(HitTestOutcome::MaximizeButton.windows_code(), 9);
        assert_eq!(HitTestOutcome::Caption.windows_code(), 2);
        assert_eq!(HitTestOutcome::Client.windows_code(), 1);
        assert_eq!(HitTestOutcome::TopLeft.windows_code(), 13);
        assert_eq!(HitTestOutcome::BottomRight.windows_code(), 17);
    }
}
