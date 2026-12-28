use std::error::Error;
use std::path::PathBuf;

use toml::{Table, Value};

#[path = "support/workspace_manifest.rs"]
mod workspace_manifest;

use workspace_manifest::{read_manifest, workspace_directory};

const CRATES_WITH_THE_EXCEPTION: [&str; 2] = ["wdt-platform-clock", "wdt-tcp-acknowledgement"];

fn package_name(manifest: &Table) -> Result<&str, Box<dyn Error>> {
    manifest
        .get("package")
        .and_then(|package| package.get("name"))
        .and_then(|name| name.as_str())
        .ok_or_else(|| "the manifest has no package name".into())
}

fn member_directories(workspace_manifest: &Table) -> Result<Vec<PathBuf>, Box<dyn Error>> {
    let members = workspace_manifest
        .get("workspace")
        .and_then(|workspace| workspace.get("members"))
        .and_then(|members| members.as_array())
        .ok_or("the workspace manifest lists no members")?;
    let mut directories = Vec::new();
    for member in members {
        let pattern = member.as_str().ok_or("a workspace member is not a string")?;
        match pattern.strip_suffix("/*") {
            Some(parent) => {
                let mut children = Vec::new();
                for entry in std::fs::read_dir(workspace_directory().join(parent))? {
                    let path = entry?.path();
                    if path.join("Cargo.toml").is_file() {
                        children.push(path);
                    }
                }
                children.sort();
                directories.extend(children);
            }
            None => directories.push(workspace_directory().join(pattern)),
        }
    }
    Ok(directories)
}

fn inherits_workspace_lints_only(manifest: &Table) -> bool {
    let Some(Value::Table(lints)) = manifest.get("lints") else {
        return false;
    };
    lints.len() == 1 && lints.get("workspace") == Some(&Value::Boolean(true))
}

fn members_outside_the_exception(workspace_manifest: &Table) -> Result<Vec<String>, Box<dyn Error>> {
    let mut offenders = Vec::new();
    for directory in member_directories(workspace_manifest)? {
        let manifest = read_manifest(&directory.join("Cargo.toml"))?;
        let name = package_name(&manifest)?;
        if !CRATES_WITH_THE_EXCEPTION.contains(&name) && !inherits_workspace_lints_only(&manifest) {
            offenders.push(name.to_owned());
        }
    }
    Ok(offenders)
}

#[test]
fn every_other_member_inherits_the_workspace_lints_and_nothing_else() -> Result<(), Box<dyn Error>> {
    let workspace_manifest = read_manifest(&workspace_directory().join("Cargo.toml"))?;

    let offenders = members_outside_the_exception(&workspace_manifest)?;

    assert_eq!(offenders, Vec::<String>::new());
    Ok(())
}

#[test]
fn the_member_list_contains_the_crate_with_the_exception_and_the_application() -> Result<(), Box<dyn Error>> {
    let workspace_manifest = read_manifest(&workspace_directory().join("Cargo.toml"))?;
    let mut names = Vec::new();
    for directory in member_directories(&workspace_manifest)? {
        names.push(package_name(&read_manifest(&directory.join("Cargo.toml"))?)?.to_owned());
    }

    for expected in CRATES_WITH_THE_EXCEPTION {
        assert!(names.contains(&expected.to_owned()));
    }
    assert!(names.contains(&"wdt-desktop".to_owned()));
    Ok(())
}

#[test]
fn the_guard_flags_a_manifest_that_overrides_a_workspace_lint() {
    let overriding: Table = "[package]\nname = \"sample\"\n[lints.rust]\nunsafe_code = \"allow\"\n"
        .parse()
        .unwrap();
    let inheriting_with_an_extra: Table =
        "[package]\nname = \"sample\"\n[lints]\nworkspace = true\n[lints.rust]\nunsafe_code = \"allow\"\n"
            .parse()
            .unwrap();
    let inheriting: Table = "[package]\nname = \"sample\"\n[lints]\nworkspace = true\n"
        .parse()
        .unwrap();

    assert!(!inherits_workspace_lints_only(&overriding));
    assert!(!inherits_workspace_lints_only(&inheriting_with_an_extra));
    assert!(inherits_workspace_lints_only(&inheriting));
}
