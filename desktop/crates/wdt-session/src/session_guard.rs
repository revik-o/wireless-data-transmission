use std::sync::Arc;

use tokio::time::Instant;
use wdt_crypto::NoiseRole;
use wdt_protocol::{
    ControlMessage, ErrorCode, PairingFailureReason, PairingRequest, PairingResult, PairingToken, ProtocolTimeouts,
    UuidIdentifier,
};

use crate::{
    Binding, ConnectionIntent, ConnectionLimits, ConnectionPurpose, MessageDirection, MessageFamily,
    MessageTransferIdentifier, PairingAdmission, PairingResultDirection, PeerStanding, SessionBinding,
    SessionDisplacement, SessionEndReason, SessionScope, SessionStanding,
};

#[derive(Clone, Debug, PartialEq, Eq)]
pub(crate) enum Admission {
    Ignore,
    Deliver,
    DeliverAndClose,
    ReplyAndClose(ControlMessage),
    Answer(ErrorCode),
    AnswerAndClose(ErrorCode),
    Displaced(SessionDisplacement),
}

#[derive(bon::Builder)]
pub(crate) struct SessionGuard {
    standing: SessionStanding,
    local_role: NoiseRole,
    connection_intent: ConnectionIntent,
    scope: SessionScope,
    connection_limits: Arc<ConnectionLimits>,
    pairing_admission: Arc<dyn PairingAdmission>,
    admitted_pairing_token: Option<PairingToken>,
    binding: SessionBinding,
    #[builder(skip = Instant::now() + ProtocolTimeouts::UNKNOWN_DEVICE_BINDING)]
    binding_deadline: Instant,
    #[builder(skip)]
    pairing_deadline: Option<Instant>,
    #[builder(skip = false)]
    has_received_first_message: bool,
}

impl SessionGuard {
    pub(crate) fn closing_deadline(&self) -> Option<(Instant, SessionEndReason)> {
        let is_unbound_control_session_of_unknown_device = self.scope.is_unknown_device()
            && self.connection_intent.connection_purpose == ConnectionPurpose::Control
            && self.binding.current() == Binding::Unbound;
        if is_unbound_control_session_of_unknown_device {
            return Some((self.binding_deadline, SessionEndReason::BindingDeadlineMissed));
        }
        self.pairing_deadline
            .map(|deadline| (deadline, SessionEndReason::PairingFinished))
    }

    pub(crate) fn has_lost_standing(&self) -> bool {
        self.standing.is_lost()
    }

    pub(crate) fn binding(&self) -> &SessionBinding {
        &self.binding
    }

    pub(crate) fn bound_transfer(&self) -> Option<UuidIdentifier> {
        match self.binding.current() {
            Binding::Transfer(identifier) => Some(identifier),
            _ => self.connection_intent.transfer_identifier.clone(),
        }
    }

    pub(crate) fn admit(&mut self, message: &ControlMessage) -> Admission {
        let admission = self.judge(message);
        if matches!(admission, Admission::Deliver | Admission::DeliverAndClose) {
            self.binding.note_message(message);
        }
        admission
    }

    fn judge(&mut self, message: &ControlMessage) -> Admission {
        if self.has_lost_standing() {
            return Admission::AnswerAndClose(ErrorCode::UntrustedPeer);
        }
        let family = MessageFamily::of(message);
        if family == MessageFamily::Error {
            return Admission::Deliver;
        }
        if let Some(admitted_token) = self.admitted_pairing_token.clone() {
            return self.admit_on_token_session(message, family, &admitted_token);
        }
        if !self.has_received_first_message {
            self.has_received_first_message = true;
            if self.first_message_is_refused(message) {
                return Admission::AnswerAndClose(ErrorCode::UntrustedPeer);
            }
        }
        if !self.is_carried_in_this_direction(message, family) {
            return Admission::Answer(ErrorCode::UnexpectedMessage);
        }
        match (self.binding.current(), message) {
            (Binding::Pairing, ControlMessage::PairingRequest(_)) => return Admission::Ignore,
            (Binding::Unbound, ControlMessage::PairingRequest(request)) if self.is_over_request_rate(request) => {
                return Admission::AnswerAndClose(ErrorCode::RateLimited);
            }
            (Binding::Unbound | Binding::Transfer(_), ControlMessage::TransferOffer(_))
                if self.is_of_a_stranger() && self.admit_counted_request(true) =>
            {
                return Admission::AnswerAndClose(ErrorCode::RateLimited);
            }
            _ => {}
        }
        self.bind(message, family)
    }

    fn is_carried_in_this_direction(&self, message: &ControlMessage, family: MessageFamily) -> bool {
        let purpose = self.connection_intent.connection_purpose;
        let remote_is_initiator = self.local_role == NoiseRole::Responder;
        family.is_carried_by(purpose) && MessageDirection::of(message, purpose).allows(remote_is_initiator)
    }

    fn admit_on_token_session(
        &mut self,
        message: &ControlMessage,
        family: MessageFamily,
        admitted_token: &PairingToken,
    ) -> Admission {
        let is_of_this_direction = self.is_carried_in_this_direction(message, family);
        let is_pairing_message_of_this_direction = family == MessageFamily::Pairing && is_of_this_direction;
        match (self.binding.current(), message) {
            (Binding::Unbound, ControlMessage::PairingRequest(request)) if request.pairing_token.is_some() => {
                if self.is_over_request_rate(request) {
                    return Admission::AnswerAndClose(ErrorCode::RateLimited);
                }
                if request.pairing_token.as_ref() != Some(admitted_token) {
                    return Admission::ReplyAndClose(ControlMessage::PairingResult(PairingResult {
                        trusted: false,
                        failure_reason: Some(PairingFailureReason::PairingRejected),
                    }));
                }
                if let Err(displacement) = self.binding.bind(Binding::Pairing) {
                    return Admission::Displaced(displacement);
                }
                self.pairing_deadline = Some(Instant::now() + ProtocolTimeouts::PAIRING_ATTEMPT);
                Admission::Deliver
            }
            (Binding::Pairing, ControlMessage::PairingRequest(_)) if is_of_this_direction => Admission::Ignore,
            (Binding::Pairing, _) if family == MessageFamily::CodeExchange => {
                Admission::Answer(ErrorCode::UnexpectedMessage)
            }
            (Binding::Pairing, ControlMessage::PairingResult(_)) if is_pairing_message_of_this_direction => {
                if self.binding.record_pairing_result(PairingResultDirection::Received) {
                    Admission::DeliverAndClose
                } else {
                    Admission::Deliver
                }
            }
            (Binding::Pairing, _) if is_pairing_message_of_this_direction => Admission::Deliver,
            _ => Admission::AnswerAndClose(ErrorCode::UntrustedPeer),
        }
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
                self.standing
                    .trust_view()
                    .accepted_unfinished_transfers(self.standing.remote_fingerprint())
                    .contains(identifier)
            })
    }

    fn is_of_a_stranger(&self) -> bool {
        let standing = self
            .standing
            .trust_view()
            .standing_of(self.standing.remote_fingerprint());
        standing == PeerStanding::Unknown
    }

    fn is_over_request_rate(&self, request: &PairingRequest) -> bool {
        let trust_view = self.standing.trust_view();
        if let Some(token) = &request.pairing_token {
            let is_taken_here = self
                .admitted_pairing_token
                .as_ref()
                .is_none_or(|admitted| admitted == token);
            if is_taken_here && trust_view.is_pairing_token_valid(token) {
                return false;
            }
        } else if self
            .pairing_admission
            .claim_expected_crossing_request(self.standing.remote_fingerprint())
        {
            return false;
        }
        let is_of_a_stranger = self.is_of_a_stranger();
        (is_of_a_stranger && self.pairing_admission.are_strangers_paused())
            || self.admit_counted_request(is_of_a_stranger)
    }

    fn admit_counted_request(&self, is_of_a_stranger: bool) -> bool {
        self.connection_limits
            .admit_request(*self.standing.remote_fingerprint(), is_of_a_stranger)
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
        match (self.binding.current(), family) {
            (Binding::Unbound, MessageFamily::Pairing | MessageFamily::Transfer) => self.bind_on_receipt(message),
            (Binding::Pairing, MessageFamily::Pairing) => Admission::Deliver,
            (Binding::Pairing | Binding::Transfer(_), MessageFamily::CodeExchange) => {
                Self::deliver_if(self.binding.advance_code_exchange(message))
            }
            (Binding::Transfer(bound), MessageFamily::Transfer | MessageFamily::StreamFeedback) => {
                Self::deliver_if(message_transfer == Some(&bound))
            }
            _ => Admission::Answer(ErrorCode::UnexpectedMessage),
        }
    }

    fn bind_on_receipt(&mut self, message: &ControlMessage) -> Admission {
        let started = Binding::started_by(message).filter(|_| self.local_role == NoiseRole::Responder);
        let Some(binding) = started else {
            return Admission::Answer(ErrorCode::UnexpectedMessage);
        };
        match self.binding.bind(binding) {
            Ok(()) => Admission::Deliver,
            Err(displacement) => Admission::Displaced(displacement),
        }
    }

    fn deliver_if(condition: bool) -> Admission {
        if condition {
            Admission::Deliver
        } else {
            Admission::Answer(ErrorCode::UnexpectedMessage)
        }
    }
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;

    use wdt_crypto::NoiseRole;
    use wdt_protocol::{ControlMessage, ErrorCode, PairingFailureReason, PairingResult, PairingToken, UuidIdentifier};

    use std::time::Duration;

    use tokio::time::{Instant, advance};

    use super::{Admission, SessionGuard};
    use crate::test_support::{FakePairingAdmission, FakeTrustView, fingerprint_of_key_seed};
    use crate::{
        ConnectionIntent, ConnectionLimits, ConnectionPurpose, PairingResultDirection, PeerStanding, SessionBinding,
        SessionEndReason, SessionScope, SessionStanding,
    };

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
        guard_with(scope, purpose, view, None)
    }

    fn guard_with(
        scope: SessionScope,
        purpose: ConnectionPurpose,
        view: &Arc<FakeTrustView>,
        admitted_pairing_token: Option<PairingToken>,
    ) -> SessionGuard {
        let standing = SessionStanding::builder()
            .trust_view(view.clone())
            .remote_fingerprint(fingerprint_of_key_seed(3))
            .admitted_standing(view.standing_of_key_seed(3))
            .identity_generation(0)
            .revocation_count(0)
            .build();
        SessionGuard::builder()
            .standing(standing)
            .local_role(NoiseRole::Responder)
            .connection_intent(ConnectionIntent::builder().connection_purpose(purpose).build())
            .scope(scope)
            .connection_limits(Arc::new(ConnectionLimits::default()))
            .pairing_admission(Arc::new(FakePairingAdmission::default()))
            .maybe_admitted_pairing_token(admitted_pairing_token)
            .binding(SessionBinding::new(None, None))
            .build()
    }

    fn token_session(view: &Arc<FakeTrustView>) -> SessionGuard {
        let shown = PairingToken::new(TOKEN.to_owned()).unwrap();
        view.set_valid_token(shown.clone());
        guard_with(
            SessionScope::UnknownVisibleToEveryone,
            ConnectionPurpose::Control,
            view,
            Some(shown),
        )
    }

    fn request_with_token() -> ControlMessage {
        decode(&format!(r#"{{"type":"pairingRequest","pairingToken":"{TOKEN}"}}"#))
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

    fn sas_message(type_name: &str, member: &str) -> ControlMessage {
        decode(&format!(r#"{{"type":"{type_name}","{member}":"{}"}}"#, "0".repeat(64)))
    }

    fn sas_nonce() -> ControlMessage {
        sas_message("sasNonce", "initiatorNonce")
    }

    #[test]
    fn a_message_of_the_code_exchange_binds_nothing_and_passes_only_in_its_turn() {
        let view = FakeTrustView::arc();
        let refused = Admission::Answer(ErrorCode::UnexpectedMessage);
        let mut unbound = guard(SessionScope::FullTrust, ConnectionPurpose::Control, &view);
        assert_eq!(unbound.admit(&sas_nonce()), refused);
        assert_eq!(unbound.admit(&pairing_request()), Admission::Deliver);
        assert_eq!(unbound.admit(&sas_nonce()), refused);
        unbound
            .binding()
            .advance_code_exchange(&sas_message("sasCommitment", "commitment"));
        assert_eq!(unbound.admit(&sas_nonce()), Admission::Deliver);
        assert_eq!(unbound.admit(&sas_nonce()), refused);

        let mut resumed = guard(SessionScope::FullTrust, ConnectionPurpose::Control, &view);
        assert_eq!(resumed.admit(&cancel(TRANSFER)), Admission::Deliver);
        resumed
            .binding()
            .advance_code_exchange(&sas_message("sasCommitment", "commitment"));
        assert_eq!(resumed.admit(&sas_nonce()), refused);

        let mut presence = guard(SessionScope::FullTrust, ConnectionPurpose::Presence, &view);
        assert_eq!(presence.admit(&sas_nonce()), refused);
    }

    #[test]
    fn a_session_opened_for_named_messages_only_refuses_the_code_exchange_as_its_first_message() {
        let view = FakeTrustView::arc();
        let mut pairing_only = guard(
            SessionScope::UnknownPairingScreenOpen,
            ConnectionPurpose::Control,
            &view,
        );

        assert_eq!(
            pairing_only.admit(&sas_nonce()),
            Admission::AnswerAndClose(ErrorCode::UntrustedPeer)
        );
    }

    #[tokio::test]
    async fn a_token_session_refuses_the_code_exchange() {
        let view = FakeTrustView::arc();
        let mut token = token_session(&view);
        assert_eq!(token.admit(&request_with_token()), Admission::Deliver);

        assert_eq!(
            token.admit(&sas_nonce()),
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

    #[test]
    fn a_token_admitted_session_whose_request_carries_another_token_gets_pairing_rejected() {
        let view = FakeTrustView::arc();
        let mut scanner = token_session(&view);
        let other_token = decode(r#"{"type":"pairingRequest","pairingToken":"JBSWY3DPEHPK3PXPJBSWY3DPEA"}"#);

        assert_eq!(
            scanner.admit(&other_token),
            Admission::ReplyAndClose(ControlMessage::PairingResult(PairingResult {
                trusted: false,
                failure_reason: Some(PairingFailureReason::PairingRejected),
            }))
        );
        assert!(view.is_token_still_valid());
    }

    #[test]
    fn a_token_admitted_session_whose_request_carries_the_same_token_reaches_the_application() {
        let view = FakeTrustView::arc();
        let mut scanner = token_session(&view);

        assert_eq!(scanner.admit(&request_with_token()), Admission::Deliver);
    }

    #[test]
    fn a_token_admitted_session_is_for_pairing_only_for_its_whole_life() {
        let view = FakeTrustView::arc();
        let mut offering_first = token_session(&view);
        assert_eq!(
            offering_first.admit(&cancel(TRANSFER)),
            Admission::AnswerAndClose(ErrorCode::UntrustedPeer)
        );

        let mut offering_later = token_session(&view);
        assert_eq!(offering_later.admit(&request_with_token()), Admission::Deliver);
        assert_eq!(
            offering_later.admit(&cancel(TRANSFER)),
            Admission::AnswerAndClose(ErrorCode::UntrustedPeer)
        );
    }

    #[test]
    fn a_token_admitted_session_closes_once_both_pairing_results_are_exchanged() {
        let view = FakeTrustView::arc();
        let mut scanner = token_session(&view);
        assert_eq!(scanner.admit(&request_with_token()), Admission::Deliver);
        let result = decode(r#"{"type":"pairingResult","trusted":true}"#);

        scanner.binding().record_pairing_result(PairingResultDirection::Sent);

        assert_eq!(scanner.admit(&result), Admission::DeliverAndClose);
    }

    #[tokio::test(start_paused = true)]
    async fn the_binding_deadline_of_a_token_session_hands_over_to_the_pairing_timer_at_its_request() {
        let view = FakeTrustView::arc();
        let start = Instant::now();
        let mut scanner = token_session(&view);
        assert_eq!(
            scanner.closing_deadline(),
            Some((start + Duration::from_secs(10), SessionEndReason::BindingDeadlineMissed))
        );

        advance(Duration::from_millis(9_999)).await;
        assert_eq!(scanner.admit(&request_with_token()), Admission::Deliver);

        assert_eq!(
            scanner.closing_deadline(),
            Some((
                start + Duration::from_millis(129_999),
                SessionEndReason::PairingFinished
            ))
        );
    }

    #[test]
    fn a_receiver_message_from_the_initiator_is_unexpected_and_a_sender_message_from_the_responder_too() {
        let view = FakeTrustView::arc();
        let mut on_responder = guard(SessionScope::FullTrust, ConnectionPurpose::Control, &view);
        let completed = decode(&format!(
            r#"{{"type":"transferCompleted","transferIdentifier":"{TRANSFER}","verifiedEntryCount":1,"failedEntryCount":0,"receivedBytes":1}}"#
        ));
        assert_eq!(
            on_responder.admit(&completed),
            Admission::Answer(ErrorCode::UnexpectedMessage)
        );

        let mut on_initiator = guard(SessionScope::FullTrust, ConnectionPurpose::Control, &view);
        on_initiator.local_role = NoiseRole::Initiator;
        assert_eq!(
            on_initiator.admit(&resume(TRANSFER)),
            Admission::Answer(ErrorCode::UnexpectedMessage)
        );
        on_initiator.binding().bind_if_unbound(&resume(TRANSFER)).unwrap();
        assert_eq!(on_initiator.admit(&completed), Admission::Deliver);
        assert_eq!(
            on_initiator.bound_transfer().as_ref().map(UuidIdentifier::as_text),
            Some(TRANSFER)
        );
    }

    #[test]
    fn an_unbound_initiator_session_refuses_received_binding_messages_and_stays_unbound() {
        let view = FakeTrustView::arc();
        let mut on_initiator = guard(SessionScope::FullTrust, ConnectionPurpose::Control, &view);
        on_initiator.local_role = NoiseRole::Initiator;
        let decision = decode(&format!(
            r#"{{"type":"transferDecision","transferIdentifier":"{TRANSFER}","decision":"accepted","trustSender":false,"maximumParallelStreams":1}}"#
        ));

        for message in [decision, pairing_request(), cancel(TRANSFER)] {
            assert_eq!(
                on_initiator.admit(&message),
                Admission::Answer(ErrorCode::UnexpectedMessage),
                "{message:?}"
            );
        }
        assert_eq!(on_initiator.bound_transfer(), None);
    }

    #[test]
    fn an_identity_reset_closes_the_session_of_an_unknown_device_before_its_next_message() {
        let view = FakeTrustView::arc();
        let mut unknown = guard(
            SessionScope::UnknownVisibleToEveryone,
            ConnectionPurpose::Control,
            &view,
        );

        view.reset_identity();

        assert_eq!(
            unknown.admit(&pairing_request()),
            Admission::AnswerAndClose(ErrorCode::UntrustedPeer)
        );
    }
}
