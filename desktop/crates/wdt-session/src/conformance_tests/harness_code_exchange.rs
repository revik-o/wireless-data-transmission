use wdt_crypto::{SasAwaitingReveal, SasCode, SasCommitmentValue, SasExchangeSeed, SasExchangeStart, SasNonceValue};
use wdt_protocol::{ControlMessage, SasCommitment, SasNonce, SasReveal, SasValue};

use crate::test_support::finished_noise_sessions;

#[derive(Default)]
pub struct HarnessCodeExchange {
    commitment: Option<SasCommitmentValue>,
    awaiting_reveal: Option<SasAwaitingReveal>,
    computed_code: Option<SasCode>,
}

impl HarnessCodeExchange {
    pub fn receive(&mut self, message: &ControlMessage, case_name: &str) {
        match message {
            ControlMessage::SasCommitment(body) => {
                self.commitment = Some(SasCommitmentValue::from_bytes(*body.commitment.as_bytes()));
            }
            ControlMessage::SasReveal(body) => {
                let awaiting_reveal = self.awaiting_reveal.take().expect("a reveal before the nonce");
                let responder_nonce = SasNonceValue::from_bytes(*body.responder_nonce.as_bytes());
                let code = awaiting_reveal.check_reveal(&responder_nonce);
                self.computed_code = Some(code.unwrap_or_else(|error| panic!("{case_name}: {error}")));
            }
            other => panic!("{case_name}: {other:?} is not a message to the initiator"),
        }
    }

    pub fn nonce_message(&mut self, seed: SasExchangeSeed, nonce: [u8; 32]) -> ControlMessage {
        let Ok(SasExchangeStart::Initiator(initiator)) = seed.start_with_fixed_nonce(nonce) else {
            panic!("the harness does not play the initiator");
        };
        let commitment = self.commitment.take().expect("no commitment was received");
        let awaiting_reveal = initiator.accept_commitment(commitment).unwrap();
        let initiator_nonce = SasValue::from_bytes(*awaiting_reveal.initiator_nonce().as_bytes());
        self.awaiting_reveal = Some(awaiting_reveal);
        ControlMessage::SasNonce(SasNonce { initiator_nonce })
    }

    pub fn has_commitment(&self) -> bool {
        self.commitment.is_some()
    }

    pub fn computed_code(&self) -> Option<SasCode> {
        self.computed_code
    }
}

#[test]
#[should_panic(expected = "does not match the commitment")]
fn a_reveal_that_does_not_open_the_commitment_fails_the_case() {
    let (initiator, _) = finished_noise_sessions();
    let mut exchange = HarnessCodeExchange::default();
    let commitment = SasValue::from_bytes([0; 32]);
    exchange.receive(&ControlMessage::SasCommitment(SasCommitment { commitment }), "case");
    exchange.nonce_message(initiator.sas_exchange_seed(), [1; 32]);

    let responder_nonce = SasValue::from_bytes([2; 32]);
    exchange.receive(&ControlMessage::SasReveal(SasReveal { responder_nonce }), "case");
}
