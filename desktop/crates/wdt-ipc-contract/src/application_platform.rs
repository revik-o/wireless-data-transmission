use serde::{Deserialize, Serialize};
use specta::Type;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize, Type)]
#[serde(rename_all = "camelCase")]
pub enum ApplicationPlatform {
    Windows,
    Linux,
}

impl ApplicationPlatform {
    pub fn current() -> Self {
        if cfg!(target_os = "windows") {
            Self::Windows
        } else {
            Self::Linux
        }
    }
}

#[cfg(test)]
mod tests {
    use super::ApplicationPlatform;

    #[cfg(target_os = "linux")]
    #[test]
    fn linux_builds_report_linux() {
        assert_eq!(ApplicationPlatform::current(), ApplicationPlatform::Linux);
    }

    #[cfg(target_os = "windows")]
    #[test]
    fn windows_builds_report_windows() {
        assert_eq!(ApplicationPlatform::current(), ApplicationPlatform::Windows);
    }

    #[test]
    fn serializes_as_a_lowercase_word() {
        assert_eq!(
            serde_json::to_string(&ApplicationPlatform::Windows).unwrap(),
            "\"windows\""
        );
        assert_eq!(serde_json::to_string(&ApplicationPlatform::Linux).unwrap(), "\"linux\"");
    }
}
