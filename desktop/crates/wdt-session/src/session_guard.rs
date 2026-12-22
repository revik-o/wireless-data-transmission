use std::sync::Arc;

use wdt_crypto::DeviceFingerprint;
use wdt_protocol::{ControlMessage, ErrorCode, UuidIdentifier};

use crate::{
    ConnectionIntent, ConnectionLimits, ConnectionPurpose, LocalTrustView, MessageFamily, MessageTransferIdentifier,
    PeerStanding, SessionScope,
};

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Admission {
    Deliver,
    Answer(ErrorCode),
    AnswerAndClose(ErrorCode),
}

#[derive(Clone, Debug, PartialEq, Eq)]
enum Binding {
    Unbound,
    Pairing,
    Transfer(UuidIdentifier),
}

#[derive(bon::Builder)]
pub struct SessionGuard {
    remote_fingerprint: DeviceFingerprint,
    connection_intent: ConnectionIntent,
    scope: SessionScope,
    admitted_standing: PeerStanding,
    trust_view: Arc<dyn LocalTrustView>,
    connection_limits: Arc<ConnectionLimits>,
    #[builder(skip = Binding::Unbound)]
    binding: Binding,
    #[builder(skip = false)]
    has_received_first_message: bool,
}

impl SessionGuard {
    pub fn is_unbound_control_session_of_unknown_device(&self) -> bool {
        self.scope.is_unknown_device()
            && self.connection_intent.connection_purpose == ConnectionPurpose::Control
            && self.binding == Binding::Unbound
    }

    pub fn has_lost_standing(&self) -> bool {
        self.trust_view.standing_of(&self.remote_fingerprint) < self.admitted_standing
    }

    pub fn bound_transfer(&self) -> Option<&UuidIdentifier> {
        match &self.binding {
            Binding::Transfer(identifier) => Some(identifier),
            _ => self.connection_intent.transfer_identifier.as_ref(),
        }
    }

    pub fn admit(&mut self, message: &ControlMessage) -> Admission {
        if self.has_lost_standing() {
            return Admission::AnswerAndClose(ErrorCode::UntrustedPeer);
        }
        let family = MessageFamily::of(message);
        if family == MessageFamily::Error {
            return Admission::Deliver;
        }
        if !self.has_received_first_message {
            self.has_received_first_message = true;
            if self.first_message_is_refused(message) {
                return Admission::AnswerAndClose(ErrorCode::UntrustedPeer);
            }
        }
        if !family.is_carried_by(self.connection_intent.connection_purpose) {
            return Admission::Answer(ErrorCode::UnexpectedMessage);
        }
        if self.is_request_that_counts(message) && self.is_over_request_limit(message) {
            return Admission::AnswerAndClose(ErrorCode::RateLimited);
        }
        self.bind(message, family)
    }

    fn first_message_is_refused(&self, message: &ControlMessage) -> bool {
        match self.scope {
            SessionScope::FullTrust | SessionScope::UnknownVisibleToEveryone => false,
            SessionScope::UnknownPairingScreenOpen => {
                !(matches!(message, ControlMessage::PairingRequest(_)) || self.is_message_of_accepted_transfer(message))
            }
            SessionScope::UnknownWithAcceptedTransfer => !self.is_message_of_accepted_transfer(message),
        }
    }

    fn is_message_of_accepted_transfer(&self, message: &ControlMessage) -> bool {
        let is_resume_or_cancel = matches!(
            message,
            ControlMessage::EntryRestart(_)
                | ControlMessage::TransferResumeRequest(_)
                | ControlMessage::TransferCancel(_)
        );
        is_resume_or_cancel
            && MessageTransferIdentifier::of(message).is_some_and(|identifier| {
                self.trust_view
                    .accepted_unfinished_transfers(&self.remote_fingerprint)
                    .contains(identifier)
            })
    }

    fn is_request_that_counts(&self, message: &ControlMessage) -> bool {
        self.scope.is_unknown_device()
            && matches!(
                message,
                ControlMessage::PairingRequest(_) | ControlMessage::TransferOffer(_)
            )
    }

    fn is_over_request_limit(&self, message: &ControlMessage) -> bool {
        let has_valid_token = match message {
            ControlMessage::PairingRequest(request) => request
                .pairing_token
                .as_ref()
                .is_some_and(|token| self.trust_view.is_pairing_token_valid(token)),
            _ => false,
        };
        self.connection_limits
            .admit_unknown_request(self.remote_fingerprint, has_valid_token)
            .is_err()
    }

    fn bind(&mut self, message: &ControlMessage, family: MessageFamily) -> Admission {
        let message_transfer = MessageTransferIdentifier::of(message);
        match self.connection_intent.connection_purpose {
            ConnectionPurpose::Presence => Admission::Deliver,
            ConnectionPurpose::TransferData => {
                let is_own_transfer = message_transfer == self.connection_intent.transfer_identifier.as_ref();
                Self::deliver_if(is_own_transfer || message_transfer.is_none())
            }
            ConnectionPurpose::Control => self.bind_control_session(message, family, message_transfer),
        }
    }

    fn bind_control_session(
        &mut self,
        message: &ControlMessage,
        family: MessageFamily,
        message_transfer: Option<&UuidIdentifier>,
    ) -> Admission {
        if family == MessageFamily::ClipboardFilesRequest {
            return Admission::Deliver;
        }
        match (&self.binding, family) {
            (Binding::Unbound, MessageFamily::Pairing) => {
                self.bind_to(message, Binding::Pairing, matches_pairing_start)
            }
            (Binding::Unbound, MessageFamily::Transfer) => {
                let binding = message_transfer.cloned().map_or(Binding::Unbound, Binding::Transfer);
                self.bind_to(message, binding, matches_transfer_start)
            }
            (Binding::Pairing, MessageFamily::Pairing) => Admission::Deliver,
            (Binding::Transfer(bound), MessageFamily::Transfer | MessageFamily::StreamFeedback) => {
                Self::deliver_if(message_transfer == Some(bound))
            }
            _ => Admission::Answer(ErrorCode::UnexpectedMessage),
        }
    }

    fn bind_to(
        &mut self,
        message: &ControlMessage,
        binding: Binding,
        can_start: fn(&ControlMessage) -> bool,
    ) -> Admission {
        if !can_start(message) || binding == Binding::Unbound {
            return Admission::Answer(ErrorCode::UnexpectedMessage);
        }
        self.binding = binding;
        Admission::Deliver
    }

    fn deliver_if(condition: bool) -> Admission {
        if condition {
            Admission::Deliver
        } else {
            Admission::Answer(ErrorCode::UnexpectedMessage)
        }
    }
}

fn matches_pairing_start(message: &ControlMessage) -> bool {
    matches!(message, ControlMessage::PairingRequest(_))
}

fn matches_transfer_start(message: &ControlMessage) -> bool {
    matches!(
        message,
        ControlMessage::TransferOffer(_)
            | ControlMessage::EntryRestart(_)
            | ControlMessage::TransferResumeRequest(_)
            | ControlMessage::TransferCancel(_)
    )
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;

    use wdt_protocol::{ControlMessage, ErrorCode, PairingToken};

    use super::{Admission, SessionGuard};
    use crate::test_support::{FakeTrustView, fingerprint_of_key_seed};
    use crate::{ConnectionIntent, ConnectionLimits, ConnectionPurpose, PeerStanding, SessionScope};

    const TRANSFER: &str = "6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b";
    const OTHER_TRANSFER: &str = "7f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b";
    const TOKEN: &str = "AAAAAAAAAAAAAAAAAAAAAAAAAA";

    fn decode(text: &str) -> ControlMessage {
        ControlMessage::decode(text.as_bytes()).unwrap()
    }

    fn cancel(transfer: &str) -> ControlMessage {
        decode(&format!(
            r#"{{"type":"transferCancel","transferIdentifier":"{transfer}","reason":"userRequested"}}"#
        ))
    }

    fn resume(transfer: &str) -> ControlMessage {
        decode(&format!(
            r#"{{"type":"transferResumeRequest","transferIdentifier":"{transfer}"}}"#
        ))
    }

    fn pairing_request() -> ControlMessage {
        decode(r#"{"type":"pairingRequest"}"#)
    }

    fn guard(scope: SessionScope, purpose: ConnectionPurpose, view: &Arc<FakeTrustView>) -> SessionGuard {
        SessionGuard::builder()
            .remote_fingerprint(fingerprint_of_key_seed(3))
            .connection_intent(ConnectionIntent::builder().connection_purpose(purpose).build())
            .scope(scope)
            .admitted_standing(view.standing_of_key_seed(3))
            .trust_view(view.clone())
            .connection_limits(Arc::new(ConnectionLimits::default()))
            .build()
    }

    #[test]
    fn a_message_that_the_purpose_does_not_carry_is_answered_and_the_session_continues() {
        let view = FakeTrustView::arc();
        let mut presence = guard(SessionScope::FullTrust, ConnectionPurpose::Presence, &view);

        assert_eq!(
            presence.admit(&pairing_request()),
            Admission::Answer(ErrorCode::UnexpectedMessage)
        );
    }

    #[test]
    fn a_control_session_binds_to_the_kind_of_its_first_message_and_refuses_the_other_kind() {
        let view = FakeTrustView::arc();
        let mut pairing = guard(SessionScope::FullTrust, ConnectionPurpose::Control, &view);
        assert_eq!(pairing.admit(&pairing_request()), Admission::Deliver);
        assert_eq!(
            pairing.admit(&cancel(TRANSFER)),
            Admission::Answer(ErrorCode::UnexpectedMessage)
        );

        let mut transfer = guard(SessionScope::FullTrust, ConnectionPurpose::Control, &view);
        assert_eq!(transfer.admit(&cancel(TRANSFER)), Admission::Deliver);
        assert_eq!(transfer.admit(&resume(TRANSFER)), Admission::Deliver);
        assert_eq!(
            transfer.admit(&resume(OTHER_TRANSFER)),
            Admission::Answer(ErrorCode::UnexpectedMessage)
        );
        assert_eq!(
            transfer.admit(&pairing_request()),
            Admission::Answer(ErrorCode::UnexpectedMessage)
        );
    }

    #[test]
    fn an_unbound_control_session_refuses_a_message_that_starts_nothing() {
        let view = FakeTrustView::arc();
        let mut unbound = guard(SessionScope::FullTrust, ConnectionPurpose::Control, &view);

        let confirmation = decode(r#"{"type":"pairingConfirmation","sasConfirmed":true}"#);

        assert_eq!(
            unbound.admit(&confirmation),
            Admission::Answer(ErrorCode::UnexpectedMessage)
        );
    }

    #[test]
    fn an_unknown_device_with_an_accepted_transfer_may_only_resume_or_cancel_that_transfer_first() {
        let view = FakeTrustView::arc();
        view.accept_transfer(fingerprint_of_key_seed(3));
        let first_messages = [
            (pairing_request(), Admission::AnswerAndClose(ErrorCode::UntrustedPeer)),
            (
                resume(OTHER_TRANSFER),
                Admission::AnswerAndClose(ErrorCode::UntrustedPeer),
            ),
            (
                cancel(OTHER_TRANSFER),
                Admission::AnswerAndClose(ErrorCode::UntrustedPeer),
            ),
            (resume(TRANSFER), Admission::Deliver),
            (cancel(TRANSFER), Admission::Deliver),
        ];
        for (message, expected) in first_messages {
            let mut unknown = guard(
                SessionScope::UnknownWithAcceptedTransfer,
                ConnectionPurpose::Control,
                &view,
            );

            assert_eq!(unknown.admit(&message), expected, "{message:?}");
        }
    }

    #[test]
    fn an_unknown_device_with_the_pairing_screen_open_may_pair_but_not_offer() {
        let view = FakeTrustView::arc();
        let mut pairing_screen = guard(
            SessionScope::UnknownPairingScreenOpen,
            ConnectionPurpose::Control,
            &view,
        );

        assert_eq!(pairing_screen.admit(&pairing_request()), Admission::Deliver);
        let offer = decode(&format!(
            r#"{{"type":"transferOffer","transferIdentifier":"{TRANSFER}","title":"t","itemCount":1,"items":[{{"itemIndex":0,"displayName":"a.txt","itemKind":"file","sizeBytes":1}}],"manifestStreaming":false,"clipboardContentKind":"none","sentAtEpochMilliseconds":1}}"#
        ));
        let mut offering = guard(
            SessionScope::UnknownPairingScreenOpen,
            ConnectionPurpose::Control,
            &view,
        );
        assert_eq!(
            offering.admit(&offer),
            Admission::AnswerAndClose(ErrorCode::UntrustedPeer)
        );
    }

    #[test]
    fn the_fourth_request_in_a_minute_from_an_unknown_device_is_rate_limited_but_a_valid_token_is_not() {
        let view = FakeTrustView::arc();
        view.set_valid_token(PairingToken::new(TOKEN.to_owned()).unwrap());
        let mut unknown = guard(
            SessionScope::UnknownVisibleToEveryone,
            ConnectionPurpose::Control,
            &view,
        );
        for _ in 0..3 {
            assert_eq!(unknown.admit(&pairing_request()), Admission::Deliver);
        }
        assert_eq!(
            unknown.admit(&pairing_request()),
            Admission::AnswerAndClose(ErrorCode::RateLimited)
        );

        let with_token = decode(&format!(r#"{{"type":"pairingRequest","pairingToken":"{TOKEN}"}}"#));
        assert_eq!(unknown.admit(&with_token), Admission::Deliver);
    }

    #[test]
    fn a_standing_that_dropped_since_the_handshake_closes_the_session_before_the_message_is_processed() {
        let view = FakeTrustView::arc();
        view.set_standing(fingerprint_of_key_seed(3), PeerStanding::TrustedByPairing);
        let mut trusted = guard(SessionScope::FullTrust, ConnectionPurpose::Control, &view);
        assert_eq!(trusted.admit(&pairing_request()), Admission::Deliver);

        view.set_standing(fingerprint_of_key_seed(3), PeerStanding::Unknown);

        assert_eq!(
            trusted.admit(&pairing_request()),
            Admission::AnswerAndClose(ErrorCode::UntrustedPeer)
        );
    }
}
