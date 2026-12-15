use std::error::Error;
use std::path::Path;

use toml::Table;

#[path = "support/workspace_manifest.rs"]
mod workspace_manifest;

use workspace_manifest::{read_manifest, workspace_directory};

const OVERRIDDEN_RUST_LINTS: [&str; 1] = ["unsafe_code"];
const ADDED_CLIPPY_LINTS: [&str; 2] = ["allow_attributes", "multiple_unsafe_ops_per_block"];

fn lint_table(manifest: &Table, path: &[&str]) -> Table {
    let mut current = manifest;
    for key in path {
        match current.get(*key).and_then(|value| value.as_table()) {
            Some(next) => current = next,
            None => return Table::new(),
        }
    }
    current.clone()
}

fn without(table: &Table, names: &[&str]) -> Table {
    let mut remaining = table.clone();
    for name in names {
        remaining.remove(*name);
    }
    remaining
}

fn clock_manifest() -> Result<Table, Box<dyn Error>> {
    read_manifest(&Path::new(env!("CARGO_MANIFEST_DIR")).join("Cargo.toml"))
}

fn workspace_manifest() -> Result<Table, Box<dyn Error>> {
    read_manifest(&workspace_directory().join("Cargo.toml"))
}

#[test]
fn the_crate_keeps_the_workspace_rust_lints_except_unsafe_code_which_the_crate_denies() -> Result<(), Box<dyn Error>> {
    let workspace_rust = lint_table(&workspace_manifest()?, &["workspace", "lints", "rust"]);
    let crate_rust = lint_table(&clock_manifest()?, &["lints", "rust"]);

    assert_eq!(
        without(&crate_rust, &OVERRIDDEN_RUST_LINTS),
        without(&workspace_rust, &OVERRIDDEN_RUST_LINTS)
    );
    assert_eq!(
        crate_rust.get("unsafe_code").and_then(|level| level.as_str()),
        Some("deny")
    );
    assert_eq!(
        workspace_rust.get("unsafe_code").and_then(|level| level.as_str()),
        Some("forbid")
    );
    Ok(())
}

#[test]
fn the_crate_keeps_the_workspace_clippy_lints_and_adds_exactly_two_denials() -> Result<(), Box<dyn Error>> {
    let workspace_clippy = lint_table(&workspace_manifest()?, &["workspace", "lints", "clippy"]);
    let crate_clippy = lint_table(&clock_manifest()?, &["lints", "clippy"]);

    assert_eq!(without(&crate_clippy, &ADDED_CLIPPY_LINTS), workspace_clippy);
    for name in ADDED_CLIPPY_LINTS {
        assert_eq!(
            crate_clippy.get(name).and_then(|level| level.as_str()),
            Some("deny"),
            "{name} must be denied"
        );
    }
    assert_eq!(crate_clippy.len(), workspace_clippy.len() + ADDED_CLIPPY_LINTS.len());
    Ok(())
}

#[test]
fn the_guard_detects_a_drifted_clippy_table() -> Result<(), Box<dyn Error>> {
    let workspace_clippy = lint_table(&workspace_manifest()?, &["workspace", "lints", "clippy"]);
    let mut drifted = lint_table(&clock_manifest()?, &["lints", "clippy"]);
    drifted.insert("pedantic".to_owned(), toml::Value::String("allow".to_owned()));

    assert_ne!(without(&drifted, &ADDED_CLIPPY_LINTS), workspace_clippy);
    Ok(())
}
