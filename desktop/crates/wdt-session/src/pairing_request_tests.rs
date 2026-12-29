use std::sync::Arc;

use wdt_crypto::NoiseRole;
use wdt_protocol::{ControlMessage, ErrorCode, PairingFailureReason, PairingResult, PairingToken};

use crate::test_support::{FakePairingAdmission, FakeTrustView, fingerprint_of_key_seed};
use crate::{
    Admission, ConnectionIntent, ConnectionLimits, PeerStanding, SessionBinding, SessionGuard, SessionScope,
    SessionStanding,
};

const ADMITTED_TOKEN: &str = "AAAAAAAAAAAAAAAAAAAAAAAAAA";
const OTHER_TOKEN: &str = "JBSWY3DPEHPK3PXPJBSWY3DPEA";
const OFFER: &str = r#"{"type":"transferOffer","transferIdentifier":"6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b","title":"t","itemCount":1,"items":[{"itemIndex":0,"displayName":"a","itemKind":"file","sizeBytes":1}],"manifestStreaming":false,"clipboardContentKind":"none","sentAtEpochMilliseconds":1}"#;

#[derive(Default)]
struct Device {
    view: Arc<FakeTrustView>,
    limits: Arc<ConnectionLimits>,
    admission: Arc<FakePairingAdmission>,
}

impl Device {
    fn session_of(&self, seed: u8, admitted_token: Option<&str>) -> SessionGuard {
        let standing = SessionStanding::builder()
            .trust_view(self.view.clone())
            .remote_fingerprint(fingerprint_of_key_seed(seed))
            .admitted_standing(self.view.standing_of_key_seed(seed))
            .identity_generation(0)
            .revocation_count(0)
            .build();
        SessionGuard::builder()
            .standing(standing)
            .local_role(NoiseRole::Responder)
            .connection_intent(ConnectionIntent::control())
            .scope(SessionScope::UnknownVisibleToEveryone)
            .connection_limits(self.limits.clone())
            .pairing_admission(self.admission.clone())
            .maybe_admitted_pairing_token(admitted_token.map(token))
            .binding(SessionBinding::new(None, None))
            .build()
    }

    fn first_answer(&self, seed: u8, message: &ControlMessage) -> Admission {
        self.session_of(seed, None).admit(message)
    }

    fn count_one_request_of_each(&self, seeds: &[u8]) {
        for seed in seeds {
            assert_eq!(self.first_answer(*seed, &request(None)), Admission::Deliver);
        }
    }

    fn use_up_the_total_of_the_strangers(&self) {
        self.count_one_request_of_each(&[20, 20, 20, 21, 21, 21, 22, 22, 22, 23]);
    }
}

fn token(text: &str) -> PairingToken {
    PairingToken::new(text.to_owned()).unwrap()
}

fn request(pairing_token: Option<&str>) -> ControlMessage {
    let member = pairing_token.map_or_else(String::new, |text| format!(r#","pairingToken":"{text}""#));
    ControlMessage::decode(format!(r#"{{"type":"pairingRequest"{member}}}"#).as_bytes()).unwrap()
}

fn rate_limited() -> Admission {
    Admission::AnswerAndClose(ErrorCode::RateLimited)
}

fn rejected() -> Admission {
    Admission::ReplyAndClose(ControlMessage::PairingResult(PairingResult {
        trusted: false,
        failure_reason: Some(PairingFailureReason::PairingRejected),
    }))
}

#[test]
fn a_repeat_on_the_session_of_the_attempt_is_ignored_and_not_counted_and_one_on_a_new_session_is_not() {
    let device = Device::default();
    for _ in 0..3 {
        let mut session = device.session_of(3, None);
        assert_eq!(session.admit(&request(None)), Admission::Deliver);
        for _ in 0..3 {
            assert_eq!(session.admit(&request(None)), Admission::Ignore);
        }
    }

    assert_eq!(device.first_answer(3, &request(None)), rate_limited());
}

#[test]
fn a_valid_token_is_let_in_while_the_rate_is_used_up_and_strangers_are_paused() {
    let device = Device::default();
    device.use_up_the_total_of_the_strangers();
    device.admission.pause_strangers();
    device.view.set_valid_token(token(ADMITTED_TOKEN));

    assert_eq!(
        device.first_answer(3, &request(Some(ADMITTED_TOKEN))),
        Admission::Deliver
    );
    assert_eq!(device.first_answer(3, &request(Some(OTHER_TOKEN))), rate_limited());
}

#[test]
fn the_expected_crossing_request_is_let_in_once_while_the_rate_is_used_up_and_strangers_are_paused() {
    let device = Device::default();
    device.use_up_the_total_of_the_strangers();
    device.admission.pause_strangers();
    device.admission.expect_crossing_request(fingerprint_of_key_seed(3));

    assert_eq!(device.first_answer(3, &request(None)), Admission::Deliver);
    assert_eq!(device.first_answer(3, &request(None)), rate_limited());
}

#[test]
fn a_crossing_request_does_not_count_and_a_request_with_a_token_does_not_claim_the_expectation() {
    let device = Device::default();
    device.admission.expect_crossing_request(fingerprint_of_key_seed(3));
    assert_eq!(device.first_answer(3, &request(Some(OTHER_TOKEN))), Admission::Deliver);

    for _ in 0..3 {
        assert_eq!(device.first_answer(3, &request(None)), Admission::Deliver);
    }
    assert_eq!(device.first_answer(3, &request(None)), rate_limited());
}

#[test]
fn a_pause_refuses_strangers_only_and_what_a_pause_refuses_does_not_count() {
    let device = Device::default();
    device
        .view
        .set_standing(fingerprint_of_key_seed(4), PeerStanding::TrustedByPairing);
    let paused = Device {
        view: device.view.clone(),
        limits: device.limits.clone(),
        admission: Arc::default(),
    };
    paused.admission.pause_strangers();
    for _ in 0..5 {
        assert_eq!(paused.first_answer(3, &request(None)), rate_limited());
    }

    assert_eq!(paused.first_answer(4, &request(None)), Admission::Deliver);
    for _ in 0..3 {
        assert_eq!(device.first_answer(3, &request(None)), Admission::Deliver);
    }
}

#[test]
fn offers_and_requests_of_a_stranger_count_together_and_those_of_a_trusted_device_stand_apart() {
    let device = Device::default();
    let offer = ControlMessage::decode(OFFER.as_bytes()).unwrap();
    assert_eq!(device.first_answer(3, &offer), Admission::Deliver);
    for _ in 0..2 {
        assert_eq!(device.first_answer(3, &request(None)), Admission::Deliver);
    }
    assert_eq!(device.first_answer(3, &offer), rate_limited());
    assert_eq!(device.first_answer(3, &request(None)), rate_limited());

    for (seed, standing) in [(4, PeerStanding::TrustedByPairing), (5, PeerStanding::TrustedFromOffer)] {
        device.view.set_standing(fingerprint_of_key_seed(seed), standing);
        for _ in 0..3 {
            assert_eq!(device.first_answer(seed, &request(None)), Admission::Deliver);
        }
        assert_eq!(device.first_answer(seed, &request(None)), rate_limited());
        assert_eq!(device.first_answer(seed, &offer), Admission::Deliver);
    }
    for seed in [20, 20, 20, 21, 21, 21, 22] {
        assert_eq!(device.first_answer(seed, &request(None)), Admission::Deliver);
    }
    assert_eq!(device.first_answer(23, &request(None)), rate_limited());
}

#[test]
fn a_request_on_a_transfer_bound_session_and_an_offer_on_a_pairing_bound_one_are_refused_and_not_counted() {
    let offer = ControlMessage::decode(OFFER.as_bytes()).unwrap();
    for (first, second) in [(offer.clone(), request(None)), (request(None), offer)] {
        let device = Device::default();
        let mut session = device.session_of(3, None);
        assert_eq!(session.admit(&first), Admission::Deliver);
        for _ in 0..3 {
            assert_eq!(session.admit(&second), Admission::Answer(ErrorCode::UnexpectedMessage));
        }

        device.count_one_request_of_each(&[3, 3]);
        assert_eq!(device.first_answer(3, &request(None)), rate_limited());
    }
}

#[test]
fn a_token_session_takes_no_other_valid_token_and_counts_the_request() {
    let device = Device::default();
    device.view.set_valid_token(token(OTHER_TOKEN));
    let mut session = device.session_of(3, Some(ADMITTED_TOKEN));
    assert_eq!(session.admit(&request(Some(OTHER_TOKEN))), rejected());

    device.count_one_request_of_each(&[20, 20, 20, 21, 21, 21, 22, 22, 22]);
    let mut session = device.session_of(3, Some(ADMITTED_TOKEN));

    assert_eq!(session.admit(&request(Some(OTHER_TOKEN))), rate_limited());
}

#[test]
fn a_request_without_a_token_on_a_token_session_is_untrusted_before_the_rate_is_checked() {
    let device = Device::default();
    device.use_up_the_total_of_the_strangers();
    device.admission.expect_crossing_request(fingerprint_of_key_seed(3));
    let mut session = device.session_of(3, Some(ADMITTED_TOKEN));

    assert_eq!(
        session.admit(&request(None)),
        Admission::AnswerAndClose(ErrorCode::UntrustedPeer)
    );
}

#[test]
fn a_token_session_ignores_a_second_request() {
    let device = Device::default();
    device.view.set_valid_token(token(ADMITTED_TOKEN));
    let mut session = device.session_of(3, Some(ADMITTED_TOKEN));
    assert_eq!(session.admit(&request(Some(ADMITTED_TOKEN))), Admission::Deliver);

    assert_eq!(session.admit(&request(Some(ADMITTED_TOKEN))), Admission::Ignore);
}
