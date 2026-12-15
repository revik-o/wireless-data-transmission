#![cfg(windows)]

use std::io::Error;
use std::os::windows::fs::symlink_file;
use std::path::Path;

pub struct WindowsSymbolicLink;

impl WindowsSymbolicLink {
    const PRIVILEGE_NOT_HELD_CODE: i32 = 1314;

    pub fn create_or_skip(target: &Path, link: &Path) -> bool {
        match symlink_file(target, link) {
            Ok(()) => true,
            Err(failure) if Self::is_missing_privilege(&failure) => {
                eprintln!("SKIPPED: this account lacks the privilege to create symbolic links: {failure}");
                false
            }
            Err(failure) => panic!("the symbolic link could not be created: {failure}"),
        }
    }

    fn is_missing_privilege(failure: &Error) -> bool {
        failure.raw_os_error() == Some(Self::PRIVILEGE_NOT_HELD_CODE)
    }
}

#[cfg(test)]
mod tests {
    use std::path::PathBuf;

    use super::WindowsSymbolicLink;

    fn empty_directory(name: &str) -> PathBuf {
        let directory = std::env::temp_dir().join(format!("wdt-windows-link-{name}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&directory);
        std::fs::create_dir_all(&directory).unwrap();
        directory
    }

    #[test]
    fn a_created_symbolic_link_reads_through_to_its_target() {
        let directory = empty_directory("reads-through");
        let target = directory.join("target.txt");
        std::fs::write(&target, "content").unwrap();
        let link = directory.join("link.txt");

        if !WindowsSymbolicLink::create_or_skip(&target, &link) {
            return;
        }

        assert_eq!(std::fs::read_to_string(&link).unwrap(), "content");
    }
}
