use std::io;

use crate::process_hardening::PlatformHardening;

pub struct WindowsProcessHardening;

impl PlatformHardening for WindowsProcessHardening {
    fn apply() -> io::Result<()> {
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::WindowsProcessHardening;
    use crate::process_hardening::PlatformHardening;

    #[test]
    fn applying_succeeds() {
        assert!(WindowsProcessHardening::apply().is_ok());
    }
}
