use wdt_crypto::DeviceFingerprint;
use wdt_protocol::{ErrorCode, PresenceVisibility};

use crate::{ConnectionIntent, ConnectionPurpose, LocalTrustView, PeerStanding};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SessionScope {
    FullTrust,
    UnknownVisibleToEveryone,
    UnknownPairingScreenOpen,
    UnknownWithAcceptedTransfer,
}

impl SessionScope {
    pub fn is_unknown_device(self) -> bool {
        self != Self::FullTrust
    }
}

pub struct ResponderTrustCheck;

impl ResponderTrustCheck {
    pub fn evaluate(
        trust_view: &dyn LocalTrustView,
        fingerprint: &DeviceFingerprint,
        standing: PeerStanding,
        intent: &ConnectionIntent,
    ) -> Result<SessionScope, ErrorCode> {
        let purpose = intent.connection_purpose;
        match standing {
            PeerStanding::TrustedFromOffer if purpose == ConnectionPurpose::Presence => Err(ErrorCode::UntrustedPeer),
            PeerStanding::TrustedByPairing | PeerStanding::TrustedFromOffer => {
                Self::trusted_scope(trust_view, fingerprint, intent)
            }
            PeerStanding::Unknown if purpose != ConnectionPurpose::Control => Err(ErrorCode::UntrustedPeer),
            PeerStanding::Unknown => {
                Self::unknown_control_scope(trust_view, fingerprint).ok_or(ErrorCode::UntrustedPeer)
            }
        }
    }

    fn trusted_scope(
        trust_view: &dyn LocalTrustView,
        fingerprint: &DeviceFingerprint,
        intent: &ConnectionIntent,
    ) -> Result<SessionScope, ErrorCode> {
        if intent.connection_purpose != ConnectionPurpose::TransferData {
            return Ok(SessionScope::FullTrust);
        }
        let is_known_transfer = intent.transfer_identifier.as_ref().is_some_and(|identifier| {
            trust_view
                .accepted_unfinished_transfers(fingerprint)
                .contains(identifier)
        });
        if is_known_transfer {
            Ok(SessionScope::FullTrust)
        } else {
            Err(ErrorCode::TransferNotFound)
        }
    }

    fn unknown_control_scope(trust_view: &dyn LocalTrustView, fingerprint: &DeviceFingerprint) -> Option<SessionScope> {
        if trust_view.visibility() == PresenceVisibility::Everyone {
            Some(SessionScope::UnknownVisibleToEveryone)
        } else if trust_view.is_pairing_screen_open() {
            Some(SessionScope::UnknownPairingScreenOpen)
        } else if !trust_view.accepted_unfinished_transfers(fingerprint).is_empty() {
            Some(SessionScope::UnknownWithAcceptedTransfer)
        } else {
            None
        }
    }
}

#[cfg(test)]
mod tests {
    use wdt_crypto::DeviceFingerprint;
    use wdt_protocol::{ErrorCode, PresenceVisibility, UuidIdentifier};

    use super::{ResponderTrustCheck, SessionScope};
    use crate::test_support::FakeTrustView;
    use crate::{ConnectionIntent, ConnectionPurpose, LocalTrustView, PeerStanding};

    fn fingerprint() -> DeviceFingerprint {
        DeviceFingerprint::of_public_key(&[5; 32])
    }

    fn intent_for(purpose: ConnectionPurpose) -> ConnectionIntent {
        ConnectionIntent::builder().connection_purpose(purpose).build()
    }

    fn scope(trust_view: &FakeTrustView, purpose: ConnectionPurpose) -> Option<SessionScope> {
        ResponderTrustCheck::evaluate(
            trust_view,
            &fingerprint(),
            trust_view.standing_of(&fingerprint()),
            &intent_for(purpose),
        )
        .ok()
    }

    fn transfer_data_intent(transfer_identifier: &str) -> ConnectionIntent {
        ConnectionIntent::builder()
            .connection_purpose(ConnectionPurpose::TransferData)
            .transfer_identifier(UuidIdentifier::new(transfer_identifier.to_owned()).unwrap())
            .stream_index(crate::StreamIndex::new(1).unwrap())
            .build()
    }

    #[test]
    fn a_device_trusted_by_pairing_may_open_every_purpose() {
        let trust_view = FakeTrustView::with_standing(fingerprint(), PeerStanding::TrustedByPairing);

        for purpose in [ConnectionPurpose::Control, ConnectionPurpose::Presence] {
            assert_eq!(scope(&trust_view, purpose), Some(SessionScope::FullTrust));
        }
    }

    #[test]
    fn a_device_trusted_from_an_offer_gets_no_presence_session() {
        let trust_view = FakeTrustView::with_standing(fingerprint(), PeerStanding::TrustedFromOffer);

        assert_eq!(scope(&trust_view, ConnectionPurpose::Presence), None);
        assert_eq!(
            scope(&trust_view, ConnectionPurpose::Control),
            Some(SessionScope::FullTrust)
        );
    }

    #[test]
    fn an_unknown_device_may_only_open_a_control_session_by_the_first_matching_row() {
        let trust_view = FakeTrustView::default();
        assert_eq!(scope(&trust_view, ConnectionPurpose::Control), None);

        trust_view.accept_transfer(fingerprint());
        assert_eq!(
            scope(&trust_view, ConnectionPurpose::Control),
            Some(SessionScope::UnknownWithAcceptedTransfer)
        );

        trust_view.set_pairing_screen_open(true);
        trust_view.set_visibility(PresenceVisibility::Hidden);
        assert_eq!(
            scope(&trust_view, ConnectionPurpose::Control),
            Some(SessionScope::UnknownPairingScreenOpen)
        );

        trust_view.set_visibility(PresenceVisibility::Everyone);
        assert_eq!(
            scope(&trust_view, ConnectionPurpose::Control),
            Some(SessionScope::UnknownVisibleToEveryone)
        );
        assert_eq!(scope(&trust_view, ConnectionPurpose::TransferData), None);
        assert_eq!(scope(&trust_view, ConnectionPurpose::Presence), None);
    }

    #[test]
    fn a_trusted_transfer_data_session_needs_an_accepted_unfinished_transfer_of_that_device() {
        const KNOWN: &str = "6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b";
        const OTHER: &str = "7f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b";
        for standing in [PeerStanding::TrustedByPairing, PeerStanding::TrustedFromOffer] {
            let trust_view = FakeTrustView::with_standing(fingerprint(), standing);
            trust_view.accept_transfer_with_identifier(fingerprint(), UuidIdentifier::new(KNOWN.to_owned()).unwrap());

            assert_eq!(
                ResponderTrustCheck::evaluate(&trust_view, &fingerprint(), standing, &transfer_data_intent(KNOWN)),
                Ok(SessionScope::FullTrust)
            );
            assert_eq!(
                ResponderTrustCheck::evaluate(&trust_view, &fingerprint(), standing, &transfer_data_intent(OTHER)),
                Err(ErrorCode::TransferNotFound)
            );
        }
    }

    #[test]
    fn an_unknown_device_that_asks_for_transfer_data_is_untrusted_even_with_an_accepted_transfer() {
        let trust_view = FakeTrustView::default();
        trust_view.accept_transfer(fingerprint());

        assert_eq!(
            ResponderTrustCheck::evaluate(
                &trust_view,
                &fingerprint(),
                PeerStanding::Unknown,
                &transfer_data_intent("6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b")
            ),
            Err(ErrorCode::UntrustedPeer)
        );
    }
}
