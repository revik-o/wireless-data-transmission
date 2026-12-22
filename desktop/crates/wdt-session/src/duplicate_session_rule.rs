use wdt_crypto::DeviceFingerprint;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum DuplicateOutcome {
    CloseOlder,
    CloseOlderWithDuplicateSessionError,
    CloseNewerWithDuplicateSessionError,
}

pub struct DuplicateSessionRule;

impl DuplicateSessionRule {
    pub fn resolve(older_initiator: &DeviceFingerprint, newer_initiator: &DeviceFingerprint) -> DuplicateOutcome {
        if older_initiator == newer_initiator {
            DuplicateOutcome::CloseOlder
        } else if older_initiator.as_bytes() < newer_initiator.as_bytes() {
            DuplicateOutcome::CloseNewerWithDuplicateSessionError
        } else {
            DuplicateOutcome::CloseOlderWithDuplicateSessionError
        }
    }
}

#[cfg(test)]
mod tests {
    use wdt_crypto::DeviceFingerprint;

    use super::{DuplicateOutcome, DuplicateSessionRule};

    fn fingerprint(seed: u8) -> DeviceFingerprint {
        DeviceFingerprint::of_public_key(&[seed; 32])
    }

    #[test]
    fn the_same_initiator_keeps_its_newest_session() {
        assert_eq!(
            DuplicateSessionRule::resolve(&fingerprint(1), &fingerprint(1)),
            DuplicateOutcome::CloseOlder
        );
    }

    #[test]
    fn both_sides_keep_the_session_whose_initiator_has_the_smaller_fingerprint() {
        let (smaller, larger) = if fingerprint(1).as_bytes() < fingerprint(2).as_bytes() {
            (fingerprint(1), fingerprint(2))
        } else {
            (fingerprint(2), fingerprint(1))
        };

        assert_eq!(
            DuplicateSessionRule::resolve(&smaller, &larger),
            DuplicateOutcome::CloseNewerWithDuplicateSessionError
        );
        assert_eq!(
            DuplicateSessionRule::resolve(&larger, &smaller),
            DuplicateOutcome::CloseOlderWithDuplicateSessionError
        );
    }
}
