use std::fs::{File, OpenOptions};
use std::io::ErrorKind;
use std::path::Path;

use crate::{ApplicationError, RegularFileOpening};

pub struct StartupTraceFile;

impl StartupTraceFile {
    pub fn open(path: &Path) -> Result<File, ApplicationError> {
        match OpenOptions::new().write(true).create_new(true).open(path) {
            Ok(file) => Ok(file),
            Err(failure) if failure.kind() == ErrorKind::AlreadyExists => {
                RegularFileOpening::for_truncation(path).map_err(Self::classify)
            }
            Err(failure) => Err(ApplicationError::StartupTraceOpen(failure)),
        }
    }

    fn classify(failure: std::io::Error) -> ApplicationError {
        if RegularFileOpening::is_refusal(&failure) {
            ApplicationError::StartupTraceRefused {
                reason: "the path is not a regular file",
            }
        } else {
            ApplicationError::StartupTraceOpen(failure)
        }
    }
}

#[cfg(test)]
mod tests {
    use std::path::PathBuf;

    use super::StartupTraceFile;

    fn empty_directory(name: &str) -> PathBuf {
        let directory = std::env::temp_dir().join(format!("wdt-trace-file-{name}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&directory);
        std::fs::create_dir_all(&directory).unwrap();
        directory
    }

    #[test]
    fn a_missing_path_is_created() {
        let directory = empty_directory("create");
        let path = directory.join("trace.jsonl");

        StartupTraceFile::open(&path).unwrap();

        assert!(path.is_file());
    }

    #[test]
    fn an_existing_regular_file_is_truncated() {
        let directory = empty_directory("truncate");
        let path = directory.join("trace.jsonl");
        std::fs::write(&path, "old content").unwrap();

        StartupTraceFile::open(&path).unwrap();

        assert_eq!(std::fs::read_to_string(&path).unwrap(), "");
    }

    #[cfg(unix)]
    #[test]
    fn a_symbolic_link_is_refused_and_its_target_stays_untouched() {
        let directory = empty_directory("symlink");
        let target = directory.join("target.txt");
        std::fs::write(&target, "precious").unwrap();
        let link = directory.join("trace.jsonl");
        std::os::unix::fs::symlink(&target, &link).unwrap();

        let outcome = StartupTraceFile::open(&link);

        assert!(outcome.is_err());
        assert_eq!(std::fs::read_to_string(&target).unwrap(), "precious");
    }

    #[cfg(unix)]
    #[test]
    fn a_dangling_symbolic_link_is_refused_and_nothing_is_created_behind_the_link() {
        let directory = empty_directory("dangling");
        let target = directory.join("not-created.txt");
        let link = directory.join("trace.jsonl");
        std::os::unix::fs::symlink(&target, &link).unwrap();

        let outcome = StartupTraceFile::open(&link);

        assert!(outcome.is_err());
        assert!(!target.exists());
    }

    #[cfg(windows)]
    #[test]
    fn a_symbolic_link_is_refused_on_windows_and_its_target_stays_untouched() {
        let directory = empty_directory("windows-symlink");
        let target = directory.join("target.txt");
        std::fs::write(&target, "precious").unwrap();
        let link = directory.join("trace.jsonl");
        if !crate::WindowsSymbolicLink::create_or_skip(&target, &link) {
            return;
        }

        let outcome = StartupTraceFile::open(&link);

        assert!(outcome.is_err());
        assert_eq!(std::fs::read_to_string(&target).unwrap(), "precious");
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn a_pipe_is_refused_without_blocking() {
        let directory = empty_directory("pipe");
        let path = directory.join("trace.jsonl");
        assert!(
            std::process::Command::new("mkfifo")
                .arg(&path)
                .status()
                .unwrap()
                .success()
        );

        let outcome = StartupTraceFile::open(&path);

        assert!(outcome.is_err());
    }

    #[test]
    fn a_directory_is_refused() {
        let directory = empty_directory("directory");

        let outcome = StartupTraceFile::open(&directory);

        assert!(outcome.is_err());
    }
}
