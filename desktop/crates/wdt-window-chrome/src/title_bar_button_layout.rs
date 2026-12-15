use crate::TitleBarButton;

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct TitleBarButtonLayout {
    left_buttons: Vec<TitleBarButton>,
    right_buttons: Vec<TitleBarButton>,
}

impl TitleBarButtonLayout {
    pub fn new(left_buttons: Vec<TitleBarButton>, right_buttons: Vec<TitleBarButton>) -> Self {
        Self {
            left_buttons,
            right_buttons,
        }
    }

    pub fn left_buttons(&self) -> &[TitleBarButton] {
        &self.left_buttons
    }

    pub fn right_buttons(&self) -> &[TitleBarButton] {
        &self.right_buttons
    }
}

impl Default for TitleBarButtonLayout {
    fn default() -> Self {
        Self::new(
            Vec::new(),
            vec![
                TitleBarButton::Minimize,
                TitleBarButton::Maximize,
                TitleBarButton::Close,
            ],
        )
    }
}

#[cfg(test)]
mod tests {
    use super::TitleBarButtonLayout;
    use crate::TitleBarButton;

    #[test]
    fn default_layout_puts_minimize_maximize_and_close_on_the_right() {
        let layout = TitleBarButtonLayout::default();

        assert_eq!(layout.left_buttons(), [] as [TitleBarButton; 0]);
        assert_eq!(
            layout.right_buttons(),
            [
                TitleBarButton::Minimize,
                TitleBarButton::Maximize,
                TitleBarButton::Close
            ]
        );
    }

    #[test]
    fn a_layout_keeps_the_sides_that_were_given() {
        let layout = TitleBarButtonLayout::new(vec![TitleBarButton::Close], vec![TitleBarButton::Maximize]);

        assert_eq!(layout.left_buttons(), [TitleBarButton::Close]);
        assert_eq!(layout.right_buttons(), [TitleBarButton::Maximize]);
    }
}
