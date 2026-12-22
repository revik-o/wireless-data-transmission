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
    use super::WindowsSymbolicLink;

    #[test]
    fn a_created_symbolic_link_reads_through_to_its_target() {
        let directory = tempfile::tempdir().unwrap();
        let target = directory.path().join("target.txt");
        std::fs::write(&target, "content").unwrap();
        let link = directory.path().join("link.txt");

        if !WindowsSymbolicLink::create_or_skip(&target, &link) {
            return;
        }

        assert_eq!(std::fs::read_to_string(&link).unwrap(), "content");
    }
}
