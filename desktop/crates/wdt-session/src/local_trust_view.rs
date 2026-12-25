use std::sync::Arc;

use tokio::sync::{broadcast, watch};
use wdt_crypto::{DeviceFingerprint, StaticKeyPair};
use wdt_protocol::{PairingToken, PresenceVisibility, UuidIdentifier};

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub enum PeerStanding {
    Unknown,
    TrustedFromOffer,
    TrustedByPairing,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum TrustRevocation {
    Device(DeviceFingerprint),
    IdentityReset,
}

pub trait LocalTrustView: Send + Sync {
    fn standing_of(&self, fingerprint: &DeviceFingerprint) -> PeerStanding;
    fn accepted_unfinished_transfers(&self, fingerprint: &DeviceFingerprint) -> Vec<UuidIdentifier>;
    fn visibility(&self) -> PresenceVisibility;
    fn is_pairing_screen_open(&self) -> bool;
    fn valid_pairing_token(&self) -> Option<PairingToken>;
    fn identity_generation(&self) -> u64;
    fn revocation_count(&self, fingerprint: &DeviceFingerprint) -> u64;
    fn static_key_pair(&self) -> Arc<StaticKeyPair>;
    fn subscribe_revocations(&self) -> broadcast::Receiver<TrustRevocation>;
    fn subscribe_listening_allowed(&self) -> watch::Receiver<bool>;
}

impl dyn LocalTrustView + '_ {
    pub fn is_pairing_token_valid(&self, token: &PairingToken) -> bool {
        self.valid_pairing_token().is_some_and(|valid| valid == *token)
    }
}

#[cfg(test)]
mod tests {
    use super::PeerStanding;

    #[test]
    fn standings_order_from_unknown_to_paired() {
        assert!(PeerStanding::Unknown < PeerStanding::TrustedFromOffer);
        assert!(PeerStanding::TrustedFromOffer < PeerStanding::TrustedByPairing);
    }
}
