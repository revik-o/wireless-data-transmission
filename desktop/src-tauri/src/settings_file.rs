use std::fs::{File, OpenOptions};
use std::io::{ErrorKind, Read, Write};
use std::path::{Path, PathBuf};

use crate::{ApplicationError, ApplicationSettings, RegularFileOpening, WindowGeometry};

#[derive(Clone, Debug)]
pub struct SettingsFile {
    path: PathBuf,
}

impl SettingsFile {
    pub const FILE_NAME: &'static str = "settings.json";
    pub const MAXIMUM_BYTES: u64 = 64 * 1024;

    pub fn in_directory(directory: &Path) -> Self {
        Self {
            path: directory.join(Self::FILE_NAME),
        }
    }

    pub fn read(&self) -> ApplicationSettings {
        match self.read_text() {
            Ok(Some(text)) => self.parse(&text),
            Ok(None) => ApplicationSettings::default(),
            Err(reason) => {
                tracing::warn!(path = %self.path.display(), reason, "the settings file is not usable, using defaults");
                ApplicationSettings::default()
            }
        }
    }

    pub fn update_window(&self, change: impl FnOnce(WindowGeometry) -> WindowGeometry) -> Result<(), ApplicationError> {
        self.update(|current| ApplicationSettings {
            window: change(current.window),
            ..current
        })
    }

    fn update(&self, change: impl FnOnce(ApplicationSettings) -> ApplicationSettings) -> Result<(), ApplicationError> {
        let updated = change(self.read());
        self.write_atomically(&updated)
    }

    fn parse(&self, text: &str) -> ApplicationSettings {
        match serde_json::from_str::<ApplicationSettings>(text) {
            Ok(settings) => ApplicationSettings {
                window: settings.window.or_default_when_implausible(),
                ..settings
            },
            Err(failure) => {
                tracing::warn!(path = %self.path.display(), %failure, "the settings file is corrupt, using defaults");
                ApplicationSettings::default()
            }
        }
    }

    fn read_text(&self) -> Result<Option<String>, String> {
        let file = match RegularFileOpening::for_reading(&self.path) {
            Ok(file) => file,
            Err(failure) if failure.kind() == ErrorKind::NotFound => return Ok(None),
            Err(failure) => return Err(failure.to_string()),
        };
        let mut text = String::new();
        file.take(Self::MAXIMUM_BYTES + 1)
            .read_to_string(&mut text)
            .map_err(|failure| failure.to_string())?;
        if u64::try_from(text.len()).map_or(true, |length| length > Self::MAXIMUM_BYTES) {
            return Err("the file is larger than the limit".to_owned());
        }
        Ok(Some(text))
    }

    fn write_atomically(&self, settings: &ApplicationSettings) -> Result<(), ApplicationError> {
        let encoded = serde_json::to_vec_pretty(settings).map_err(ApplicationError::SettingsEncode)?;
        if let Some(directory) = self.path.parent() {
            std::fs::create_dir_all(directory).map_err(ApplicationError::SettingsWrite)?;
        }
        let temporary_path = self.temporary_path();
        let outcome =
            Self::write_new_file(&temporary_path, &encoded).and_then(|()| std::fs::rename(&temporary_path, &self.path));
        if outcome.is_err() {
            let _ = std::fs::remove_file(&temporary_path);
        }
        outcome.map_err(ApplicationError::SettingsWrite)
    }

    fn temporary_path(&self) -> PathBuf {
        self.path
            .with_file_name(format!("{}.{}.tmp", Self::FILE_NAME, std::process::id()))
    }

    fn write_new_file(path: &Path, content: &[u8]) -> std::io::Result<()> {
        let mut file = match Self::create_new(path) {
            Err(failure) if failure.kind() == ErrorKind::AlreadyExists => {
                std::fs::remove_file(path)?;
                Self::create_new(path)?
            }
            outcome => outcome?,
        };
        file.write_all(content)?;
        file.sync_all()
    }

    fn create_new(path: &Path) -> std::io::Result<File> {
        OpenOptions::new().write(true).create_new(true).open(path)
    }
}

#[cfg(test)]
mod tests {
    use std::path::PathBuf;

    use super::SettingsFile;
    use crate::{ApplicationSettings, LanguagePreference, WindowGeometry};

    fn empty_directory(name: &str) -> PathBuf {
        let directory = std::env::temp_dir().join(format!("wdt-settings-{name}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&directory);
        std::fs::create_dir_all(&directory).unwrap();
        directory
    }

    #[test]
    fn a_missing_file_gives_the_defaults() {
        let directory = empty_directory("missing");

        let settings = SettingsFile::in_directory(&directory).read();

        assert_eq!(settings, ApplicationSettings::default());
    }

    #[test]
    fn a_corrupt_file_gives_the_defaults() {
        let directory = empty_directory("corrupt");
        std::fs::write(directory.join(SettingsFile::FILE_NAME), "{ this is not json").unwrap();

        let settings = SettingsFile::in_directory(&directory).read();

        assert_eq!(settings, ApplicationSettings::default());
    }

    #[test]
    fn a_file_with_a_wrong_field_type_gives_the_defaults() {
        let directory = empty_directory("wrong-type");
        std::fs::write(directory.join(SettingsFile::FILE_NAME), "{\"language\": 7}").unwrap();

        let settings = SettingsFile::in_directory(&directory).read();

        assert_eq!(settings, ApplicationSettings::default());
    }

    #[test]
    fn an_implausible_saved_window_size_is_replaced_by_the_default_size() {
        let directory = empty_directory("implausible");
        std::fs::write(
            directory.join(SettingsFile::FILE_NAME),
            "{\"language\": \"ukrainian\", \"window\": {\"widthLogicalPixels\": 3}}",
        )
        .unwrap();

        let settings = SettingsFile::in_directory(&directory).read();

        assert_eq!(settings.language, LanguagePreference::Ukrainian);
        assert_eq!(
            settings.window.width_logical_pixels(),
            WindowGeometry::DEFAULT_WIDTH_LOGICAL_PIXELS
        );
    }

    #[test]
    fn written_settings_are_read_back_unchanged() {
        let directory = empty_directory("round-trip");
        let settings = ApplicationSettings {
            language: LanguagePreference::Russian,
            window: WindowGeometry::builder()
                .width_logical_pixels(1111)
                .height_logical_pixels(777)
                .is_maximized(true)
                .build(),
        };
        let file = SettingsFile::in_directory(&directory);

        file.write_atomically(&settings).unwrap();

        assert_eq!(file.read(), settings);
    }

    #[test]
    fn writing_creates_the_missing_directory() {
        let directory = empty_directory("nested").join("deeper");

        SettingsFile::in_directory(&directory)
            .write_atomically(&ApplicationSettings::default())
            .unwrap();

        assert!(directory.join(SettingsFile::FILE_NAME).is_file());
    }

    #[test]
    fn updating_the_window_keeps_the_language_that_the_file_holds_now() {
        let directory = empty_directory("keeps-language");
        let file = SettingsFile::in_directory(&directory);
        file.write_atomically(&ApplicationSettings {
            language: LanguagePreference::English,
            window: WindowGeometry::default(),
        })
        .unwrap();
        let held_since_startup = file.read();
        file.update(|current| ApplicationSettings {
            language: LanguagePreference::Russian,
            ..current
        })
        .unwrap();

        file.update_window(|previous| previous.with_maximized(true)).unwrap();

        assert_eq!(held_since_startup.language, LanguagePreference::English);
        assert_eq!(file.read().language, LanguagePreference::Russian);
        assert!(file.read().window.is_maximized());
    }

    #[test]
    fn updating_the_language_keeps_the_window_that_the_file_holds_now() {
        let directory = empty_directory("keeps-window");
        let file = SettingsFile::in_directory(&directory);
        file.update_window(|_| WindowGeometry::builder().width_logical_pixels(999).build())
            .unwrap();

        file.update(|current| ApplicationSettings {
            language: LanguagePreference::Ukrainian,
            ..current
        })
        .unwrap();

        assert_eq!(file.read().window.width_logical_pixels(), 999);
        assert_eq!(file.read().language, LanguagePreference::Ukrainian);
    }

    #[test]
    fn a_file_over_the_size_limit_gives_the_defaults() {
        let directory = empty_directory("too-large");
        let padding = " ".repeat(usize::try_from(SettingsFile::MAXIMUM_BYTES).unwrap());
        std::fs::write(
            directory.join(SettingsFile::FILE_NAME),
            format!("{{\"language\": \"russian\"}}{padding}"),
        )
        .unwrap();

        assert_eq!(
            SettingsFile::in_directory(&directory).read(),
            ApplicationSettings::default()
        );
    }

    #[test]
    fn a_file_exactly_at_the_size_limit_is_still_read() {
        let directory = empty_directory("at-limit");
        let content = "{\"language\": \"russian\"}";
        let padding = " ".repeat(usize::try_from(SettingsFile::MAXIMUM_BYTES).unwrap() - content.len());
        std::fs::write(directory.join(SettingsFile::FILE_NAME), format!("{content}{padding}")).unwrap();

        assert_eq!(
            SettingsFile::in_directory(&directory).read().language,
            LanguagePreference::Russian
        );
    }

    #[test]
    fn a_directory_at_the_settings_path_gives_the_defaults() {
        let directory = empty_directory("directory-at-path");
        std::fs::create_dir(directory.join(SettingsFile::FILE_NAME)).unwrap();

        assert_eq!(
            SettingsFile::in_directory(&directory).read(),
            ApplicationSettings::default()
        );
    }

    #[cfg(unix)]
    #[test]
    fn a_pipe_at_the_settings_path_gives_the_defaults_without_blocking() {
        let directory = empty_directory("pipe-at-path");
        let path = directory.join(SettingsFile::FILE_NAME);
        let status = std::process::Command::new("mkfifo").arg(&path).status().unwrap();
        assert!(status.success());

        assert_eq!(
            SettingsFile::in_directory(&directory).read(),
            ApplicationSettings::default()
        );
    }

    #[cfg(unix)]
    #[test]
    fn a_symbolic_link_at_the_settings_path_gives_the_defaults() {
        let directory = empty_directory("link-at-path");
        let target = directory.join("elsewhere.json");
        std::fs::write(&target, "{\"language\": \"russian\"}").unwrap();
        std::os::unix::fs::symlink(&target, directory.join(SettingsFile::FILE_NAME)).unwrap();

        assert_eq!(
            SettingsFile::in_directory(&directory).read(),
            ApplicationSettings::default()
        );
    }

    #[cfg(windows)]
    #[test]
    fn a_symbolic_link_at_the_settings_path_gives_the_defaults_on_windows_and_its_target_stays_untouched() {
        let directory = empty_directory("windows-link-at-path");
        let target = directory.join("elsewhere.json");
        std::fs::write(&target, "{\"language\": \"russian\"}").unwrap();
        if !crate::WindowsSymbolicLink::create_or_skip(&target, &directory.join(SettingsFile::FILE_NAME)) {
            return;
        }

        assert_eq!(
            SettingsFile::in_directory(&directory).read(),
            ApplicationSettings::default()
        );
        assert_eq!(std::fs::read_to_string(&target).unwrap(), "{\"language\": \"russian\"}");
    }

    #[cfg(unix)]
    #[test]
    fn a_stale_temporary_symbolic_link_is_replaced_and_its_target_stays_untouched() {
        let directory = empty_directory("temporary-link");
        let target = directory.join("victim.txt");
        std::fs::write(&target, "precious").unwrap();
        let file = SettingsFile::in_directory(&directory);
        std::os::unix::fs::symlink(&target, file.temporary_path()).unwrap();

        file.update_window(|previous| previous.with_maximized(true)).unwrap();

        assert_eq!(std::fs::read_to_string(&target).unwrap(), "precious");
        assert!(file.read().window.is_maximized());
    }

    #[test]
    fn no_temporary_file_stays_behind_after_a_write() {
        let directory = empty_directory("no-leftover");
        let file = SettingsFile::in_directory(&directory);

        file.update_window(|previous| previous).unwrap();

        let names: Vec<String> = std::fs::read_dir(&directory)
            .unwrap()
            .map(|entry| entry.unwrap().file_name().to_string_lossy().into_owned())
            .collect();
        assert_eq!(names, [SettingsFile::FILE_NAME]);
    }
}
