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
    use std::path::PathBuf;

    use super::RegularFileOpening;

    fn empty_directory(name: &str) -> PathBuf {
        let directory = std::env::temp_dir().join(format!("wdt-regular-open-{name}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&directory);
        std::fs::create_dir_all(&directory).unwrap();
        directory
    }

    #[test]
    fn a_regular_file_opens_for_reading_and_truncation() {
        let directory = empty_directory("regular");
        let path = directory.join("file.txt");
        std::fs::write(&path, "content").unwrap();

        RegularFileOpening::for_reading(&path).unwrap();
        assert_eq!(std::fs::read_to_string(&path).unwrap(), "content");
        RegularFileOpening::for_truncation(&path).unwrap();

        assert_eq!(std::fs::read_to_string(&path).unwrap(), "");
    }

    #[test]
    fn a_missing_path_is_an_ordinary_not_found_failure() {
        let directory = empty_directory("missing");

        let failure = RegularFileOpening::for_reading(&directory.join("absent")).unwrap_err();

        assert_eq!(failure.kind(), std::io::ErrorKind::NotFound);
        assert!(!RegularFileOpening::is_refusal(&failure));
    }

    #[test]
    fn a_directory_is_refused() {
        let directory = empty_directory("directory");

        assert!(RegularFileOpening::for_reading(&directory).is_err());
        assert!(RegularFileOpening::for_truncation(&directory).is_err());
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn a_symbolic_link_is_refused_for_reading_and_truncation_and_its_target_stays_untouched() {
        let directory = empty_directory("link");
        let target = directory.join("target.txt");
        std::fs::write(&target, "precious").unwrap();
        let link = directory.join("link.txt");
        std::os::unix::fs::symlink(&target, &link).unwrap();

        assert!(RegularFileOpening::for_reading(&link).is_err());
        assert!(RegularFileOpening::for_truncation(&link).is_err());

        assert_eq!(std::fs::read_to_string(&target).unwrap(), "precious");
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn a_pipe_is_refused_without_blocking_and_a_pipe_with_no_reader_does_not_block_truncation() {
        let directory = empty_directory("pipe");
        let path = directory.join("pipe");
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
