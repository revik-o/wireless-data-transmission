use wdt_ipc_contract::ApplicationPlatform;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ShellEntryKind {
    FileManagerMenu,
    SendToShortcut,
    DesktopEntry,
    AutostartEntry,
}

impl ShellEntryKind {
    pub fn is_supported_on(self, platform: ApplicationPlatform) -> bool {
        match self {
            Self::FileManagerMenu | Self::AutostartEntry => true,
            Self::SendToShortcut => platform == ApplicationPlatform::Windows,
            Self::DesktopEntry => platform == ApplicationPlatform::Linux,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::ShellEntryKind;
    use wdt_ipc_contract::ApplicationPlatform;

    #[test]
    fn send_to_shortcut_exists_only_on_windows() {
        assert!(ShellEntryKind::SendToShortcut.is_supported_on(ApplicationPlatform::Windows));
        assert!(!ShellEntryKind::SendToShortcut.is_supported_on(ApplicationPlatform::Linux));
    }

    #[test]
    fn desktop_entry_exists_only_on_linux() {
        assert!(ShellEntryKind::DesktopEntry.is_supported_on(ApplicationPlatform::Linux));
        assert!(!ShellEntryKind::DesktopEntry.is_supported_on(ApplicationPlatform::Windows));
    }

    #[test]
    fn file_manager_menu_and_autostart_exist_on_both_platforms() {
        for platform in [ApplicationPlatform::Windows, ApplicationPlatform::Linux] {
            assert!(ShellEntryKind::FileManagerMenu.is_supported_on(platform));
            assert!(ShellEntryKind::AutostartEntry.is_supported_on(platform));
        }
    }
}
