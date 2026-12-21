use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::path::{Path, PathBuf};

use crate::file_manager_entry::{EntryBase, EntryFile, FileManager};
use crate::spike_error::SpikeError;

const EXECUTABLE_MODE: u32 = 0o755;
const PLAIN_MODE: u32 = 0o644;

#[derive(Clone, Debug)]
pub struct PrivateHome {
    home: PathBuf,
}

impl PrivateHome {
    pub fn create(root: &Path) -> Result<Self, SpikeError> {
        let real_home = std::env::var_os("HOME").map(PathBuf::from);
        let is_private = root.starts_with(std::env::temp_dir())
            && root != std::env::temp_dir()
            && real_home.as_deref() != Some(root);
        if !is_private {
            return Err(SpikeError::RefusedLocation(root.to_path_buf()));
        }
        let private_home = Self {
            home: root.join("home"),
        };
        for folder in [
            private_home.home.clone(),
            private_home.data_home(),
            private_home.configuration_home(),
            private_home.cache_home(),
        ] {
            fs::create_dir_all(folder)?;
        }
        Ok(private_home)
    }

    pub fn home(&self) -> &Path {
        &self.home
    }

    pub fn data_home(&self) -> PathBuf {
        self.home.join(".local/share")
    }

    pub fn configuration_home(&self) -> PathBuf {
        self.home.join(".config")
    }

    pub fn cache_home(&self) -> PathBuf {
        self.home.join(".cache")
    }

    pub fn install(&self, file_manager: FileManager) -> Result<PathBuf, SpikeError> {
        self.write(&file_manager.entry_file())
    }

    fn write(&self, entry_file: &EntryFile) -> Result<PathBuf, SpikeError> {
        let base = match entry_file.base {
            EntryBase::DataHome => self.data_home(),
            EntryBase::ConfigurationHome => self.configuration_home(),
        };
        let destination = base.join(&entry_file.relative_path);
        if let Some(folder) = destination.parent() {
            fs::create_dir_all(folder)?;
        }
        fs::write(&destination, &entry_file.contents)?;
        let mode = if entry_file.is_executable {
            EXECUTABLE_MODE
        } else {
            PLAIN_MODE
        };
        fs::set_permissions(&destination, fs::Permissions::from_mode(mode))?;
        Ok(destination)
    }
}

#[cfg(test)]
mod tests {
    use std::os::unix::fs::PermissionsExt;
    use std::path::{Path, PathBuf};

    use super::PrivateHome;
    use crate::file_manager_entry::FileManager;
    use crate::spike_error::SpikeError;

    fn fresh_root(label: &str) -> PathBuf {
        std::env::temp_dir().join(format!("s5-home-test-{label}-{}", std::process::id()))
    }

    #[test]
    fn refuses_roots_outside_the_temporary_folder() {
        for root in ["/home", "/", "/var/lib/something"] {
            assert!(matches!(
                PrivateHome::create(Path::new(root)),
                Err(SpikeError::RefusedLocation(_))
            ));
        }
    }

    #[test]
    fn refuses_the_temporary_folder_itself() {
        assert!(matches!(
            PrivateHome::create(&std::env::temp_dir()),
            Err(SpikeError::RefusedLocation(_))
        ));
    }

    #[test]
    fn installs_every_entry_under_the_private_home_with_its_mode() {
        let root = fresh_root("install");
        let private_home = PrivateHome::create(&root).unwrap();

        for file_manager in FileManager::ALL {
            let destination = private_home.install(file_manager).unwrap();
            let mode = std::fs::metadata(&destination)
                .unwrap()
                .permissions()
                .mode()
                & 0o777;

            assert!(destination.starts_with(&root), "{destination:?}");
            assert_eq!(
                mode == 0o755,
                file_manager.entry_file().is_executable,
                "{destination:?}"
            );
        }
        std::fs::remove_dir_all(root).unwrap();
    }
}
