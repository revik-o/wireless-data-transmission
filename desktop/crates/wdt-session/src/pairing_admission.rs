use wdt_crypto::DeviceFingerprint;

pub trait PairingAdmission: Send + Sync {
    fn claim_expected_crossing_request(&self, fingerprint: &DeviceFingerprint) -> bool;
    fn are_strangers_paused(&self) -> bool;
}
