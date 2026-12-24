use tokio::sync::broadcast;
use wdt_crypto::DeviceFingerprint;

use crate::{ExpectedPeer, LocalTrustView, TrustRevocation};

#[derive(bon::Builder)]
pub(crate) struct TrustObservation {
    pub(crate) revocations: broadcast::Receiver<TrustRevocation>,
    pub(crate) identity_generation: u64,
    expected_revocation_count: Option<u64>,
}

impl TrustObservation {
    pub(crate) fn starting_now(trust_view: &dyn LocalTrustView, expected_peer: ExpectedPeer) -> Self {
        let revocations = trust_view.subscribe_revocations();
        let expected_revocation_count = match expected_peer {
            ExpectedPeer::Fingerprint(fingerprint) => Some(trust_view.revocation_count(&fingerprint)),
            ExpectedPeer::Unverified => None,
        };
        Self::builder()
            .revocations(revocations)
            .identity_generation(trust_view.identity_generation())
            .maybe_expected_revocation_count(expected_revocation_count)
            .build()
    }

    pub(crate) fn revocation_count_of(
        &self,
        trust_view: &dyn LocalTrustView,
        remote_fingerprint: &DeviceFingerprint,
    ) -> u64 {
        self.expected_revocation_count
            .unwrap_or_else(|| trust_view.revocation_count(remote_fingerprint))
    }
}
