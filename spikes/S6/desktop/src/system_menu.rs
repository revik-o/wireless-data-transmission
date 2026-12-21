#[derive(Debug, Clone, Copy, PartialEq, Eq, bon::Builder)]
pub struct SystemMenuItemStates {
    pub is_restore_enabled: bool,
    pub is_maximize_enabled: bool,
    pub is_move_enabled: bool,
    pub is_size_enabled: bool,
    pub is_minimize_enabled: bool,
}

pub fn system_menu_item_states(
    is_maximized: bool,
    is_minimized: bool,
    is_resizable: bool,
) -> SystemMenuItemStates {
    SystemMenuItemStates::builder()
        .is_restore_enabled(is_maximized || is_minimized)
        .is_maximize_enabled(!is_maximized && is_resizable)
        .is_move_enabled(!is_maximized)
        .is_size_enabled(!is_maximized && !is_minimized && is_resizable)
        .is_minimize_enabled(!is_minimized)
        .build()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_normal_window_can_maximize_move_size_and_minimize_but_not_restore() {
        let states = system_menu_item_states(false, false, true);
        assert!(!states.is_restore_enabled);
        assert!(states.is_maximize_enabled);
        assert!(states.is_move_enabled);
        assert!(states.is_size_enabled);
        assert!(states.is_minimize_enabled);
    }

    #[test]
    fn a_maximized_window_can_restore_and_minimize_but_not_move_size_or_maximize() {
        let states = system_menu_item_states(true, false, true);
        assert!(states.is_restore_enabled);
        assert!(!states.is_maximize_enabled);
        assert!(!states.is_move_enabled);
        assert!(!states.is_size_enabled);
        assert!(states.is_minimize_enabled);
    }

    #[test]
    fn a_minimized_window_can_restore_but_not_minimize_or_size() {
        let states = system_menu_item_states(false, true, true);
        assert!(states.is_restore_enabled);
        assert!(!states.is_minimize_enabled);
        assert!(!states.is_size_enabled);
    }

    #[test]
    fn a_fixed_size_window_cannot_maximize_or_size() {
        let states = system_menu_item_states(false, false, false);
        assert!(!states.is_maximize_enabled);
        assert!(!states.is_size_enabled);
    }
}
