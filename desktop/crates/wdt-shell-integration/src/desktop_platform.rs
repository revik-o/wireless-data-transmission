#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum DesktopPlatform {
    Windows,
    Linux,
}

impl DesktopPlatform {
    pub fn current() -> Option<Self> {
        if cfg!(target_os = "windows") {
            Some(Self::Windows)
        } else if cfg!(target_os = "linux") {
            Some(Self::Linux)
        } else {
            None
        }
    }
}

#[cfg(test)]
mod tests {
    use super::DesktopPlatform;

    #[cfg(target_os = "linux")]
    #[test]
    fn linux_builds_report_linux() {
        assert_eq!(DesktopPlatform::current(), Some(DesktopPlatform::Linux));
    }

    #[cfg(target_os = "windows")]
    #[test]
    fn windows_builds_report_windows() {
        assert_eq!(DesktopPlatform::current(), Some(DesktopPlatform::Windows));
    }
}
