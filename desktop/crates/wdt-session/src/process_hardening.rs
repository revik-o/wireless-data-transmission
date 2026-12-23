use std::io;

#[cfg(target_os = "linux")]
use crate::linux_process_hardening::LinuxProcessHardening as PlatformProcessHardening;
#[cfg(target_os = "windows")]
use crate::windows_process_hardening::WindowsProcessHardening as PlatformProcessHardening;

pub(crate) trait PlatformHardening {
    fn apply() -> io::Result<()>;
}

pub struct ProcessHardening;

impl ProcessHardening {
    pub fn apply() -> io::Result<()> {
        PlatformProcessHardening::apply()
    }
}
