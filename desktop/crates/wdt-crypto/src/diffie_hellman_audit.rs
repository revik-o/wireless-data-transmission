use std::sync::OnceLock;
#[cfg(test)]
use std::sync::atomic::{AtomicU8, Ordering};

use crate::hostile_key_failure::{HostileKeyFailure, HostileKeyKind};

#[derive(Default)]
pub struct DiffieHellmanAudit {
    #[cfg(test)]
    operations_started: AtomicU8,
    failure: OnceLock<HostileKeyFailure>,
}

impl DiffieHellmanAudit {
    #[cfg(test)]
    pub fn start_operation(&self) {
        self.operations_started.fetch_add(1, Ordering::SeqCst);
    }

    pub fn record_failure(&self, kind: HostileKeyKind) {
        let failure = HostileKeyFailure {
            kind,
            #[cfg(test)]
            operation_number: self.operations_started.load(Ordering::SeqCst),
        };
        let _ = self.failure.set(failure);
    }

    pub fn failure(&self) -> Option<HostileKeyFailure> {
        self.failure.get().copied()
    }
}
