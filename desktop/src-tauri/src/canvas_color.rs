use tauri::window::Color;

pub struct CanvasColor;

impl CanvasColor {
    pub const RED: u8 = 0x0d;
    pub const GREEN: u8 = 0x0d;
    pub const BLUE: u8 = 0x0f;
    pub const OPAQUE_ALPHA: u8 = 0xff;

    pub fn as_tauri_color() -> Color {
        Color(Self::RED, Self::GREEN, Self::BLUE, Self::OPAQUE_ALPHA)
    }
}

#[cfg(test)]
mod tests {
    use std::path::PathBuf;

    use serde_json::Value;

    use super::CanvasColor;

    const DARK_CANVAS_TOKEN_PATH: [&str; 4] = ["theme", "dark", "background", "canvas"];

    fn tokens() -> Value {
        let path = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../design/tokens.json");
        serde_json::from_str(&std::fs::read_to_string(path).unwrap()).unwrap()
    }

    fn token_value<'tokens>(tokens: &'tokens Value, path: &[&str]) -> &'tokens str {
        let mut node = tokens;
        for segment in path {
            node = &node[*segment];
        }
        node["$value"].as_str().unwrap()
    }

    fn resolved_hexadecimal_color(tokens: &Value) -> String {
        let mut value = token_value(tokens, &DARK_CANVAS_TOKEN_PATH).to_owned();
        while let Some(reference) = value.strip_prefix('{').and_then(|text| text.strip_suffix('}')) {
            let path: Vec<&str> = reference.split('.').collect();
            value = token_value(tokens, &path).to_owned();
        }
        value
    }

    fn channels(hexadecimal_color: &str) -> [u8; 3] {
        let digits = hexadecimal_color.trim_start_matches('#');
        [0, 2, 4].map(|offset| u8::from_str_radix(&digits[offset..offset + 2], 16).unwrap())
    }

    #[test]
    fn canvas_color_equals_the_dark_theme_canvas_token() {
        let token_channels = channels(&resolved_hexadecimal_color(&tokens()));

        assert_eq!(
            token_channels,
            [CanvasColor::RED, CanvasColor::GREEN, CanvasColor::BLUE]
        );
    }

    #[test]
    fn the_color_is_opaque_because_windows_ignores_the_alpha_of_the_window_layer() {
        let tauri::window::Color(_, _, _, alpha) = CanvasColor::as_tauri_color();

        assert_eq!(alpha, 0xff);
    }

    #[test]
    fn channels_parse_a_hexadecimal_color() {
        assert_eq!(channels("#0d0d0f"), [13, 13, 15]);
    }
}
