use std::error::Error;
use std::path::PathBuf;

const CRATES_WITH_TEST_SUPPORT: [&str; 2] = ["wdt-crypto", "wdt-tcp-acknowledgement"];

fn manifests_of_the_dependents() -> Result<Vec<PathBuf>, Box<dyn Error>> {
    let crates_directory = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..");
    let mut manifests = vec![
        crates_directory.join("../Cargo.toml"),
        crates_directory.join("../src-tauri/Cargo.toml"),
    ];
    for entry in std::fs::read_dir(&crates_directory)? {
        let directory = entry?.path();
        if directory
            .file_name()
            .is_some_and(|name| !CRATES_WITH_TEST_SUPPORT.iter().any(|owner| name == *owner))
        {
            manifests.push(directory.join("Cargo.toml"));
        }
    }
    Ok(manifests)
}

fn sections_that_name_test_support(manifest: &str) -> Vec<&str> {
    let mut section = "";
    let mut sections = Vec::new();
    for line in manifest.lines() {
        if line.starts_with('[') {
            section = line;
        }
        if line.contains("test-support") {
            sections.push(section);
        }
    }
    sections
}

#[test]
fn only_development_dependencies_turn_on_the_test_support_feature() -> Result<(), Box<dyn Error>> {
    let mut use_count = 0;
    for path in manifests_of_the_dependents()? {
        let manifest = std::fs::read_to_string(&path)?;
        for section in sections_that_name_test_support(&manifest) {
            assert!(section.contains("dev-dependencies"), "{}: {section}", path.display());
            use_count += 1;
        }
    }

    assert!(use_count > 0, "the guard found no use at all");
    Ok(())
}

fn lines_that_name_test_support(manifest: &str) -> Vec<&str> {
    manifest.lines().filter(|line| line.contains("test-support")).collect()
}

#[test]
fn no_feature_or_dependency_of_an_owner_turns_on_a_test_support_feature() -> Result<(), Box<dyn Error>> {
    let crates_directory = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..");
    for owner in CRATES_WITH_TEST_SUPPORT {
        let manifest = std::fs::read_to_string(crates_directory.join(owner).join("Cargo.toml"))?;

        assert_eq!(
            lines_that_name_test_support(&manifest),
            ["test-support = []"],
            "{owner}"
        );
    }
    Ok(())
}

#[test]
fn the_guard_names_the_section_of_each_use() {
    let manifest = "[dependencies]\nwdt-crypto = { features = [\"test-support\"] }\n";

    assert_eq!(sections_that_name_test_support(manifest), ["[dependencies]"]);
}
