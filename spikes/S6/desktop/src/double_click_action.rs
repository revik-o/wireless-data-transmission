use serde::Serialize;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub enum DoubleClickAction {
    ToggleMaximize,
    Minimize,
    Menu,
    Nothing,
}

impl DoubleClickAction {
    pub fn from_setting_value(value: &str) -> DoubleClickAction {
        match value {
            "minimize" => DoubleClickAction::Minimize,
            "menu" => DoubleClickAction::Menu,
            "none" => DoubleClickAction::Nothing,
            _ => DoubleClickAction::ToggleMaximize,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn maps_each_documented_gnome_value() {
        assert_eq!(
            DoubleClickAction::from_setting_value("toggle-maximize"),
            DoubleClickAction::ToggleMaximize
        );
        assert_eq!(
            DoubleClickAction::from_setting_value("minimize"),
            DoubleClickAction::Minimize
        );
        assert_eq!(
            DoubleClickAction::from_setting_value("menu"),
            DoubleClickAction::Menu
        );
        assert_eq!(
            DoubleClickAction::from_setting_value("none"),
            DoubleClickAction::Nothing
        );
    }

    #[test]
    fn toggles_maximize_for_every_other_value() {
        for value in ["lower", "toggle-maximize-vertically", "", "unknown"] {
            assert_eq!(
                DoubleClickAction::from_setting_value(value),
                DoubleClickAction::ToggleMaximize,
                "{value}"
            );
        }
    }
}
