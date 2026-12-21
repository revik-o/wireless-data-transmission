use serde::Serialize;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub enum WindowButton {
    Minimize,
    Maximize,
    Close,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ButtonLayout {
    pub leading: Vec<WindowButton>,
    pub trailing: Vec<WindowButton>,
}

impl Default for ButtonLayout {
    fn default() -> ButtonLayout {
        ButtonLayout {
            leading: Vec::new(),
            trailing: vec![
                WindowButton::Minimize,
                WindowButton::Maximize,
                WindowButton::Close,
            ],
        }
    }
}

impl ButtonLayout {
    pub fn is_empty(&self) -> bool {
        self.leading.is_empty() && self.trailing.is_empty()
    }
}

fn button_from_portal_name(name: &str) -> Option<WindowButton> {
    match name {
        "minimize" => Some(WindowButton::Minimize),
        "maximize" => Some(WindowButton::Maximize),
        "close" => Some(WindowButton::Close),
        _ => None,
    }
}

fn buttons_from_portal_names(names: &[String]) -> Vec<WindowButton> {
    names
        .iter()
        .filter_map(|name| button_from_portal_name(name))
        .collect()
}

pub fn from_portal_placement(leading: &[String], trailing: &[String]) -> Option<ButtonLayout> {
    let layout = ButtonLayout {
        leading: buttons_from_portal_names(leading),
        trailing: buttons_from_portal_names(trailing),
    };
    (!layout.is_empty()).then_some(layout)
}

pub fn from_gnome_button_layout(setting: &str) -> Option<ButtonLayout> {
    let (leading_text, trailing_text) = setting.split_once(':')?;
    let split_names = |text: &str| -> Vec<String> {
        text.split(',')
            .map(|name| name.trim().to_string())
            .collect()
    };
    from_portal_placement(&split_names(leading_text), &split_names(trailing_text))
}

fn button_from_kwin_letter(letter: char) -> Option<WindowButton> {
    match letter {
        'I' => Some(WindowButton::Minimize),
        'A' => Some(WindowButton::Maximize),
        'X' => Some(WindowButton::Close),
        _ => None,
    }
}

fn buttons_from_kwin_letters(letters: &str) -> Vec<WindowButton> {
    letters
        .chars()
        .filter_map(button_from_kwin_letter)
        .collect()
}

pub fn from_kwin_letters(
    buttons_on_left: Option<&str>,
    buttons_on_right: Option<&str>,
) -> ButtonLayout {
    if buttons_on_left.is_none() && buttons_on_right.is_none() {
        return ButtonLayout::default();
    }
    ButtonLayout {
        leading: buttons_on_left
            .map(buttons_from_kwin_letters)
            .unwrap_or_default(),
        trailing: buttons_on_right
            .map(buttons_from_kwin_letters)
            .unwrap_or_else(|| ButtonLayout::default().trailing),
    }
}

pub fn parse_kwinrc_button_keys(contents: &str) -> (Option<String>, Option<String>) {
    let mut is_inside_group = false;
    let mut buttons_on_left = None;
    let mut buttons_on_right = None;
    for line in contents.lines() {
        let trimmed = line.trim();
        if trimmed.starts_with('[') {
            is_inside_group = trimmed == "[org.kde.kdecoration2]";
            continue;
        }
        if !is_inside_group {
            continue;
        }
        if let Some((key, value)) = trimmed.split_once('=') {
            match key.trim() {
                "ButtonsOnLeft" => buttons_on_left = Some(value.trim().to_string()),
                "ButtonsOnRight" => buttons_on_right = Some(value.trim().to_string()),
                _ => {}
            }
        }
    }
    (buttons_on_left, buttons_on_right)
}

#[cfg(test)]
mod tests {
    use super::*;
    use WindowButton::{Close, Maximize, Minimize};

    fn names(values: &[&str]) -> Vec<String> {
        values.iter().map(|value| (*value).to_string()).collect()
    }

    #[test]
    fn defaults_to_minimize_maximize_close_on_the_right() {
        let layout = ButtonLayout::default();
        assert!(layout.leading.is_empty());
        assert_eq!(layout.trailing, vec![Minimize, Maximize, Close]);
    }

    #[test]
    fn reads_portal_placement_with_buttons_on_the_left() {
        let layout =
            from_portal_placement(&names(&["close", "minimize", "maximize"]), &names(&[])).unwrap();
        assert_eq!(layout.leading, vec![Close, Minimize, Maximize]);
        assert!(layout.trailing.is_empty());
    }

    #[test]
    fn ignores_unknown_portal_entries() {
        let layout =
            from_portal_placement(&names(&["icon", "menu"]), &names(&["close", "above"])).unwrap();
        assert!(layout.leading.is_empty());
        assert_eq!(layout.trailing, vec![Close]);
    }

    #[test]
    fn treats_empty_portal_placement_as_missing() {
        assert_eq!(from_portal_placement(&names(&[]), &names(&[])), None);
        assert_eq!(
            from_portal_placement(&names(&["icon"]), &names(&["menu"])),
            None
        );
    }

    #[test]
    fn parses_the_gnome_default_button_layout_string() {
        let layout = from_gnome_button_layout("appmenu:close").unwrap();
        assert!(layout.leading.is_empty());
        assert_eq!(layout.trailing, vec![Close]);
    }

    #[test]
    fn parses_a_gnome_layout_with_buttons_on_both_sides() {
        let layout = from_gnome_button_layout("close,minimize:maximize").unwrap();
        assert_eq!(layout.leading, vec![Close, Minimize]);
        assert_eq!(layout.trailing, vec![Maximize]);
    }

    #[test]
    fn rejects_a_gnome_layout_without_a_colon() {
        assert_eq!(from_gnome_button_layout("close"), None);
    }

    #[test]
    fn unset_kwin_keys_mean_the_defaults() {
        assert_eq!(from_kwin_letters(None, None), ButtonLayout::default());
    }

    #[test]
    fn reads_kwin_letters_and_ignores_other_letters() {
        let layout = from_kwin_letters(Some("MSIAX"), Some("HF"));
        assert_eq!(layout.leading, vec![Minimize, Maximize, Close]);
        assert!(layout.trailing.is_empty());
    }

    #[test]
    fn an_unset_right_key_keeps_the_default_right_side() {
        let layout = from_kwin_letters(Some("M"), None);
        assert!(layout.leading.is_empty());
        assert_eq!(layout.trailing, vec![Minimize, Maximize, Close]);
    }

    #[test]
    fn parses_the_decoration_group_of_kwinrc() {
        let contents = "[Windows]\nButtonsOnLeft=ZZ\n\n[org.kde.kdecoration2]\nButtonsOnLeft=MS\nButtonsOnRight=IAX\nlibraryName=x\n\n[Other]\nButtonsOnRight=Q\n";
        assert_eq!(
            parse_kwinrc_button_keys(contents),
            (Some("MS".to_string()), Some("IAX".to_string()))
        );
    }

    #[test]
    fn finds_no_keys_when_the_group_is_missing() {
        assert_eq!(parse_kwinrc_button_keys("[General]\nx=1\n"), (None, None));
    }
}
