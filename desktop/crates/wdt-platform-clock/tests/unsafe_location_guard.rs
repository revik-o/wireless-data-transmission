use std::error::Error;
use std::path::{Path, PathBuf};

const GUARDED_CRATE: &str = "../wdt-tcp-acknowledgement";
const FILE_WITH_THE_EXCEPTION: &str = "src/windows_send_progress_query.rs";

fn source_files(directory: &Path) -> Result<Vec<PathBuf>, Box<dyn Error>> {
    let mut files = Vec::new();
    for entry in std::fs::read_dir(directory)? {
        let path = entry?.path();
        if path.is_dir() {
            files.extend(source_files(&path)?);
        } else if path.extension().is_some_and(|extension| extension == "rs") {
            files.push(path);
        }
    }
    Ok(files)
}

fn uses_the_keyword(source: &str) -> bool {
    source
        .split(|character: char| !(character.is_alphanumeric() || character == '_'))
        .any(|word| word == "unsafe")
}

#[test]
fn the_keyword_unsafe_stays_in_the_windows_file_of_the_acknowledgement_crate() -> Result<(), Box<dyn Error>> {
    let crate_directory = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join(GUARDED_CRATE);
    let mut files_with_the_keyword = Vec::new();

    for path in source_files(&crate_directory)? {
        if uses_the_keyword(&std::fs::read_to_string(&path)?) {
            files_with_the_keyword.push(path.strip_prefix(&crate_directory)?.to_owned());
        }
    }

    assert_eq!(files_with_the_keyword, [PathBuf::from(FILE_WITH_THE_EXCEPTION)]);
    Ok(())
}

#[test]
fn the_guard_reads_the_keyword_and_not_the_name_of_the_lint() {
    assert!(uses_the_keyword("let status = unsafe { call() };"));
    assert!(uses_the_keyword("unsafe fn call() {}"));
    assert!(!uses_the_keyword("#[expect(unsafe_code)]"));
}
