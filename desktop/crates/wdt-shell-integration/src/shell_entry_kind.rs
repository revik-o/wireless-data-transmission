use crate::DesktopPlatform;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ShellEntryKind {
    FileManagerMenu,
    SendToShortcut,
    DesktopEntry,
    AutostartEntry,
}

impl ShellEntryKind {
    pub fn is_supported_on(self, platform: DesktopPlatform) -> bool {
        match self {
            Self::FileManagerMenu | Self::AutostartEntry => true,
            Self::SendToShortcut => platform == DesktopPlatform::Windows,
            Self::DesktopEntry => platform == DesktopPlatform::Linux,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::ShellEntryKind;
    use crate::DesktopPlatform;

    #[test]
    fn send_to_shortcut_exists_only_on_windows() {
        assert!(ShellEntryKind::SendToShortcut.is_supported_on(DesktopPlatform::Windows));
        assert!(!ShellEntryKind::SendToShortcut.is_supported_on(DesktopPlatform::Linux));
    }

    #[test]
    fn desktop_entry_exists_only_on_linux() {
        assert!(ShellEntryKind::DesktopEntry.is_supported_on(DesktopPlatform::Linux));
        assert!(!ShellEntryKind::DesktopEntry.is_supported_on(DesktopPlatform::Windows));
    }

    #[test]
    fn file_manager_menu_and_autostart_exist_on_both_platforms() {
        for platform in [DesktopPlatform::Windows, DesktopPlatform::Linux] {
            assert!(ShellEntryKind::FileManagerMenu.is_supported_on(platform));
            assert!(ShellEntryKind::AutostartEntry.is_supported_on(platform));
        }
    }
}
