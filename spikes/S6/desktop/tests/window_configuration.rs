use std::path::PathBuf;

use serde_json::Value;

fn read_json(relative_path: &str) -> Value {
    let path = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join(relative_path);
    let contents = std::fs::read_to_string(&path).expect("read configuration file");
    serde_json::from_str(&contents).expect("parse configuration file")
}

fn main_window() -> Value {
    read_json("tauri.conf.json")["app"]["windows"][0].clone()
}

#[test]
fn the_main_window_has_no_system_decorations_and_asks_for_the_system_shadow() {
    let window = main_window();
    assert_eq!(window["decorations"], false);
    assert_eq!(window["shadow"], true);
    assert_eq!(window["resizable"], true);
}

#[test]
fn the_minimum_window_width_is_at_most_500_effective_pixels() {
    let minimum_width = main_window()["minWidth"].as_f64().expect("minWidth");
    assert!(minimum_width <= 500.0, "{minimum_width}");
}

#[test]
fn the_content_security_policy_allows_only_own_scripts_and_styles() {
    let configuration = read_json("tauri.conf.json");
    let policy = configuration["app"]["security"]["csp"]
        .as_str()
        .expect("csp");
    assert!(policy.contains("script-src 'self'"));
    assert!(policy.contains("style-src 'self'"));
    assert!(!policy.contains("unsafe-inline"));
    assert!(!policy.contains("unsafe-eval"));
}

#[test]
fn the_main_window_capability_grants_only_the_window_calls_the_title_bar_uses() {
    let capability = read_json("capabilities/main-window.json");
    let permissions: Vec<&str> = capability["permissions"]
        .as_array()
        .expect("permissions")
        .iter()
        .filter_map(Value::as_str)
        .collect();
    for required in [
        "core:window:allow-start-dragging",
        "core:window:allow-start-resize-dragging",
        "core:window:allow-minimize",
        "core:window:allow-toggle-maximize",
        "core:window:allow-close",
        "core:window:allow-is-maximized",
    ] {
        assert!(permissions.contains(&required), "{required}");
    }
    assert!(
        permissions
            .iter()
            .all(|permission| permission.starts_with("core:"))
    );
    assert!(!permissions.contains(&"core:default"));
    assert!(!permissions.contains(&"core:window:default"));
    assert_eq!(capability["windows"], serde_json::json!(["main"]));
}

#[test]
fn every_title_bar_button_has_an_accessible_name_in_the_page_script() {
    let script = std::fs::read_to_string(
        PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("frontend/titlebar.js"),
    )
    .expect("read titlebar.js");
    for label in ["Minimize", "Maximize", "Close", "Restore"] {
        assert!(script.contains(&format!("\"{label}\"")), "{label}");
    }
    assert!(script.contains("setAttribute(\"aria-label\""));
}
