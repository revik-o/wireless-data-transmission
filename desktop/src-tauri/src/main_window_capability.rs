use std::collections::BTreeSet;
use std::path::PathBuf;

use serde_json::Value;
use wdt_ipc_contract::IpcCommandNames;

fn capability_permissions() -> Vec<String> {
    let path = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("capabilities/main-window.json");
    let capability: Value = serde_json::from_str(&std::fs::read_to_string(path).unwrap()).unwrap();
    capability["permissions"]
        .as_array()
        .unwrap()
        .iter()
        .map(|permission| permission.as_str().unwrap().to_owned())
        .collect()
}

#[test]
fn the_capability_allows_exactly_the_application_commands_and_nothing_else_from_the_application() {
    let allowed: BTreeSet<String> = capability_permissions()
        .into_iter()
        .filter(|permission| !permission.contains(':'))
        .collect();

    let expected: BTreeSet<String> = IpcCommandNames::WITH_HANDLER
        .iter()
        .map(|command| format!("allow-{}", command.replace('_', "-")))
        .collect();

    assert_eq!(allowed, expected);
}

#[test]
fn the_capability_grants_no_default_permission_set() {
    let defaults: Vec<String> = capability_permissions()
        .into_iter()
        .filter(|permission| permission.ends_with(":default"))
        .collect();

    assert!(
        defaults.is_empty(),
        "default permission sets grant more than the skeleton uses: {defaults:?}"
    );
}

#[test]
fn the_core_permissions_are_the_window_controls_and_the_event_listener() {
    let core: BTreeSet<String> = capability_permissions()
        .into_iter()
        .filter(|permission| permission.starts_with("core:"))
        .collect();

    let expected: BTreeSet<String> = [
        "core:window:allow-start-dragging",
        "core:window:allow-internal-toggle-maximize",
        "core:window:allow-toggle-maximize",
        "core:window:allow-minimize",
        "core:window:allow-close",
        "core:event:allow-listen",
        "core:event:allow-unlisten",
    ]
    .into_iter()
    .map(str::to_owned)
    .collect();
    assert_eq!(core, expected);
}

#[test]
fn there_is_one_capability_file_without_remote_origins() {
    let directory = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("capabilities");
    let files: Vec<String> = std::fs::read_dir(&directory)
        .unwrap()
        .map(|entry| entry.unwrap().file_name().to_string_lossy().into_owned())
        .collect();
    let capability: Value =
        serde_json::from_str(&std::fs::read_to_string(directory.join("main-window.json")).unwrap()).unwrap();

    assert_eq!(files, ["main-window.json"]);
    assert!(capability.get("remote").is_none());
    assert_eq!(capability["windows"], serde_json::json!(["main"]));
}
