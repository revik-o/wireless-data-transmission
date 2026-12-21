#[derive(Debug, Clone, Copy, PartialEq, Eq, Default, serde::Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum MenuPlacement {
    #[default]
    Pointer,
    WindowOrigin,
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_the_names_the_page_sends() {
        let pointer: MenuPlacement = serde_json::from_str("\"pointer\"").expect("pointer");
        let origin: MenuPlacement = serde_json::from_str("\"windowOrigin\"").expect("origin");
        assert_eq!(pointer, MenuPlacement::Pointer);
        assert_eq!(origin, MenuPlacement::WindowOrigin);
    }
}
