use std::sync::Arc;

use wdt_crypto::DeviceFingerprint;

use crate::{LocalTrustView, PeerStanding};

#[derive(Clone, bon::Builder)]
pub(crate) struct SessionStanding {
    trust_view: Arc<dyn LocalTrustView>,
    remote_fingerprint: DeviceFingerprint,
    admitted_standing: PeerStanding,
    identity_generation: u64,
    revocation_count: u64,
}

impl SessionStanding {
    pub(crate) fn is_lost(&self) -> bool {
        self.trust_view.identity_generation() != self.identity_generation
            || self.trust_view.revocation_count(&self.remote_fingerprint) != self.revocation_count
            || self.trust_view.standing_of(&self.remote_fingerprint) < self.admitted_standing
    }

    pub(crate) fn trust_view(&self) -> &dyn LocalTrustView {
        &*self.trust_view
    }

    pub(crate) fn remote_fingerprint(&self) -> &DeviceFingerprint {
        &self.remote_fingerprint
    }
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;

    use super::SessionStanding;
    use crate::test_support::{FakeTrustView, fingerprint_of_key_seed};
    use crate::{LocalTrustView, PeerStanding};

    fn standing_of(view: &Arc<FakeTrustView>, admitted_standing: PeerStanding) -> SessionStanding {
        SessionStanding::builder()
            .trust_view(view.clone())
            .remote_fingerprint(fingerprint_of_key_seed(3))
            .admitted_standing(admitted_standing)
            .identity_generation(0)
            .revocation_count(view.revocation_count(&fingerprint_of_key_seed(3)))
            .build()
    }

    #[test]
    fn an_identity_reset_loses_the_standing_of_every_session_an_unknown_one_included() {
        let view = FakeTrustView::arc();
        let unknown = standing_of(&view, PeerStanding::Unknown);
        assert!(!unknown.is_lost());

        view.reset_identity();

        assert!(unknown.is_lost());
    }

    #[test]
    fn a_lower_standing_than_at_admission_is_lost_and_a_higher_one_is_not() {
        let view = FakeTrustView::arc();
        view.set_standing(fingerprint_of_key_seed(3), PeerStanding::TrustedByPairing);
        let from_offer = standing_of(&view, PeerStanding::TrustedFromOffer);
        assert!(!from_offer.is_lost());

        view.set_standing(fingerprint_of_key_seed(3), PeerStanding::Unknown);

        assert!(from_offer.is_lost());
    }

    #[test]
    fn a_removal_loses_the_standing_even_after_the_device_is_trusted_again() {
        let view = FakeTrustView::arc();
        let admitted_as_unknown = standing_of(&view, PeerStanding::Unknown);

        view.set_standing(fingerprint_of_key_seed(3), PeerStanding::TrustedFromOffer);
        assert!(!admitted_as_unknown.is_lost());
        view.remove_device(fingerprint_of_key_seed(3));
        assert!(admitted_as_unknown.is_lost());
        view.set_standing(fingerprint_of_key_seed(3), PeerStanding::TrustedByPairing);

        assert!(admitted_as_unknown.is_lost());
    }

    #[test]
    fn the_removal_of_another_device_loses_nothing() {
        let view = FakeTrustView::arc();
        let unknown = standing_of(&view, PeerStanding::Unknown);

        view.remove_device(fingerprint_of_key_seed(4));

        assert!(!unknown.is_lost());
    }
}
