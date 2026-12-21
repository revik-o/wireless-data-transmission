#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Point {
    pub horizontal: f64,
    pub vertical: f64,
}

#[derive(Debug, Clone, Copy, PartialEq, serde::Deserialize, serde::Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Rectangle {
    pub left: f64,
    pub top: f64,
    pub width: f64,
    pub height: f64,
}

impl Rectangle {
    pub fn contains(&self, point: Point) -> bool {
        point.horizontal >= self.left
            && point.horizontal < self.left + self.width
            && point.vertical >= self.top
            && point.vertical < self.top + self.height
    }

    pub fn scaled(&self, scale_factor: f64) -> Rectangle {
        Rectangle {
            left: self.left * scale_factor,
            top: self.top * scale_factor,
            width: self.width * scale_factor,
            height: self.height * scale_factor,
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct PhysicalRectangle {
    pub left: i32,
    pub top: i32,
    pub width: i32,
    pub height: i32,
}

pub const REFERENCE_DOTS_PER_INCH: f64 = 96.0;

impl Rectangle {
    pub fn to_physical_pixels(&self, dots_per_inch: u32) -> PhysicalRectangle {
        let scaled = self.scaled(f64::from(dots_per_inch) / REFERENCE_DOTS_PER_INCH);
        PhysicalRectangle {
            left: scaled.left.round() as i32,
            top: scaled.top.round() as i32,
            width: scaled.width.round() as i32,
            height: scaled.height.round() as i32,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn contains_its_top_left_corner_but_not_its_bottom_right_corner() {
        let rectangle = Rectangle {
            left: 10.0,
            top: 20.0,
            width: 30.0,
            height: 40.0,
        };
        assert!(rectangle.contains(Point {
            horizontal: 10.0,
            vertical: 20.0
        }));
        assert!(!rectangle.contains(Point {
            horizontal: 40.0,
            vertical: 60.0
        }));
    }

    #[test]
    fn scales_every_edge_by_the_factor() {
        let rectangle = Rectangle {
            left: 1.0,
            top: 2.0,
            width: 3.0,
            height: 4.0,
        };
        assert_eq!(
            rectangle.scaled(1.5),
            Rectangle {
                left: 1.5,
                top: 3.0,
                width: 4.5,
                height: 6.0
            }
        );
    }

    #[test]
    fn converts_css_pixels_to_physical_pixels_at_each_common_scaling() {
        let rectangle = Rectangle {
            left: 800.3,
            top: 0.0,
            width: 46.0,
            height: 32.0,
        };
        assert_eq!(
            rectangle.to_physical_pixels(96),
            PhysicalRectangle {
                left: 800,
                top: 0,
                width: 46,
                height: 32
            }
        );
        assert_eq!(
            rectangle.to_physical_pixels(144),
            PhysicalRectangle {
                left: 1200,
                top: 0,
                width: 69,
                height: 48
            }
        );
        assert_eq!(
            rectangle.to_physical_pixels(192),
            PhysicalRectangle {
                left: 1601,
                top: 0,
                width: 92,
                height: 64
            }
        );
    }

    #[test]
    fn converts_to_physical_pixels_at_120_dots_per_inch() {
        let rectangle = Rectangle {
            left: 800.0,
            top: 4.0,
            width: 46.0,
            height: 32.0,
        };
        assert_eq!(
            rectangle.to_physical_pixels(120),
            PhysicalRectangle {
                left: 1000,
                top: 5,
                width: 58,
                height: 40
            }
        );
    }
}
