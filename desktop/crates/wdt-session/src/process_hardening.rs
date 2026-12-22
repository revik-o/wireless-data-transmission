#[cfg(target_os = "linux")]
use crate::linux_process_hardening::LinuxProcessHardening as PlatformProcessHardening;
#[cfg(target_os = "windows")]
use crate::windows_process_hardening::WindowsProcessHardening as PlatformProcessHardening;

pub struct ProcessHardening;

impl ProcessHardening {
    pub fn apply() -> std::io::Result<()> {
        PlatformProcessHardening::apply()
    }
}
