use std::fs::{File, OpenOptions};
use std::io::{Error, ErrorKind, Result};
use std::path::Path;

use crate::LinkRefusingOpenOptions;

pub struct RegularFileOpening;

impl RegularFileOpening {
    pub fn for_reading(path: &Path) -> Result<File> {
        Self::open(OpenOptions::new().read(true), path)
    }

    pub fn for_truncation(path: &Path) -> Result<File> {
        let file = Self::open(OpenOptions::new().write(true), path)?;
        file.set_len(0)?;
        Ok(file)
    }

    pub fn is_refusal(failure: &Error) -> bool {
        failure.kind() == ErrorKind::InvalidInput
    }

    fn open(options: &mut OpenOptions, path: &Path) -> Result<File> {
        LinkRefusingOpenOptions::apply(options);
        let file = options.open(path)?;
        if !file.metadata()?.is_file() {
            return Err(Error::new(ErrorKind::InvalidInput, "the path is not a regular file"));
        }
        Ok(file)
    }
}

#[cfg(test)]
mod tests {
    use super::RegularFileOpening;

    #[test]
    fn a_regular_file_opens_for_reading_and_truncation() {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("file.txt");
        std::fs::write(&path, "content").unwrap();

        RegularFileOpening::for_reading(&path).unwrap();
        assert_eq!(std::fs::read_to_string(&path).unwrap(), "content");
        RegularFileOpening::for_truncation(&path).unwrap();

        assert_eq!(std::fs::read_to_string(&path).unwrap(), "");
    }

    #[test]
    fn a_missing_path_is_an_ordinary_not_found_failure() {
        let directory = tempfile::tempdir().unwrap();

        let failure = RegularFileOpening::for_reading(&directory.path().join("absent")).unwrap_err();

        assert_eq!(failure.kind(), std::io::ErrorKind::NotFound);
        assert!(!RegularFileOpening::is_refusal(&failure));
    }

    #[test]
    fn a_directory_is_refused() {
        let directory = tempfile::tempdir().unwrap();

        assert!(RegularFileOpening::for_reading(directory.path()).is_err());
        assert!(RegularFileOpening::for_truncation(directory.path()).is_err());
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn a_symbolic_link_is_refused_for_reading_and_truncation_and_its_target_stays_untouched() {
        let directory = tempfile::tempdir().unwrap();
        let target = directory.path().join("target.txt");
        std::fs::write(&target, "precious").unwrap();
        let link = directory.path().join("link.txt");
        std::os::unix::fs::symlink(&target, &link).unwrap();

        assert!(RegularFileOpening::for_reading(&link).is_err());
        assert!(RegularFileOpening::for_truncation(&link).is_err());

        assert_eq!(std::fs::read_to_string(&target).unwrap(), "precious");
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn a_pipe_is_refused_without_blocking_and_a_pipe_with_no_reader_does_not_block_truncation() {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("pipe");
        assert!(
            std::process::Command::new("mkfifo")
                .arg(&path)
                .status()
                .unwrap()
                .success()
        );

        let reading = RegularFileOpening::for_reading(&path).unwrap_err();
        let truncation = RegularFileOpening::for_truncation(&path).unwrap_err();

        assert!(RegularFileOpening::is_refusal(&reading));
        assert!(truncation.raw_os_error().is_some() || RegularFileOpening::is_refusal(&truncation));
    }
}
