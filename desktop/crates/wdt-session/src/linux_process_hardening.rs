use std::io;

use rustix::process::{Resource, Rlimit, setrlimit};

use crate::process_hardening::PlatformHardening;

const CORE_LIMIT_BYTES: u64 = 1;

pub struct LinuxProcessHardening;

impl PlatformHardening for LinuxProcessHardening {
    fn apply() -> io::Result<()> {
        setrlimit(
            Resource::Core,
            Rlimit {
                current: Some(CORE_LIMIT_BYTES),
                maximum: Some(CORE_LIMIT_BYTES),
            },
        )?;
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use rustix::process::{DumpableBehavior, Resource, dumpable_behavior, getrlimit};

    use super::LinuxProcessHardening;
    use crate::process_hardening::PlatformHardening;

    #[test]
    fn limits_core_dumps_to_one_byte_and_stays_dumpable() {
        LinuxProcessHardening::apply().unwrap();

        let limit = getrlimit(Resource::Core);
        assert_eq!((limit.current, limit.maximum), (Some(1), Some(1)));
        assert_eq!(dumpable_behavior().unwrap(), DumpableBehavior::Dumpable);
    }
}
