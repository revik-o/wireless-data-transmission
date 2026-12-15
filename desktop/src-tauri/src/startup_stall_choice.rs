use crate::StartupStallText;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum StartupStallChoice {
    Wait,
    Quit,
}

impl StartupStallChoice {
    pub fn from_pressed_label(label: &str) -> Self {
        if label == StartupStallText::WAIT_LABEL {
            Self::Wait
        } else {
            Self::Quit
        }
    }

    pub fn when_dialog_vanishes(allows_waiting: bool) -> Self {
        if allows_waiting { Self::Wait } else { Self::Quit }
    }
}

#[cfg(test)]
mod tests {
    use super::StartupStallChoice;

    #[test]
    fn the_wait_label_means_wait_and_every_other_label_means_quit() {
        assert_eq!(StartupStallChoice::from_pressed_label("Wait"), StartupStallChoice::Wait);
        assert_eq!(StartupStallChoice::from_pressed_label("Quit"), StartupStallChoice::Quit);
        assert_eq!(StartupStallChoice::from_pressed_label(""), StartupStallChoice::Quit);
    }

    #[test]
    fn a_dialog_that_vanishes_counts_as_wait_only_where_waiting_is_offered() {
        assert_eq!(StartupStallChoice::when_dialog_vanishes(true), StartupStallChoice::Wait);
        assert_eq!(
            StartupStallChoice::when_dialog_vanishes(false),
            StartupStallChoice::Quit
        );
    }
}
