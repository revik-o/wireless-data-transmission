use wdt_crypto::SasExchangeSeed;
use wdt_protocol::ControlMessage;

#[derive(Default)]
pub(crate) struct CodeExchangeProgress {
    seed: Option<SasExchangeSeed>,
    is_asked_for: bool,
    is_over: bool,
    completed_steps: u8,
}

impl CodeExchangeProgress {
    pub(crate) fn hold(&mut self, seed: SasExchangeSeed) {
        self.seed = Some(seed);
    }

    pub(crate) fn note(&mut self, message: &ControlMessage) {
        match message {
            ControlMessage::PairingRequest(request) => self.is_asked_for |= request.pairing_token.is_none(),
            ControlMessage::TransferOffer(_) => self.is_asked_for = true,
            ControlMessage::TransferDecision(_) | ControlMessage::PairingResult(_) => self.is_over = true,
            _ => {}
        }
    }

    pub(crate) fn advance(&mut self, message: &ControlMessage) -> bool {
        let step = match message {
            ControlMessage::SasCommitment(_) => 0,
            ControlMessage::SasNonce(_) => 1,
            ControlMessage::SasReveal(_) => 2,
            _ => return false,
        };
        let is_next = self.is_running() && step == self.completed_steps;
        if is_next {
            self.completed_steps += 1;
        }
        is_next
    }

    pub(crate) fn take_seed(&mut self) -> Option<SasExchangeSeed> {
        if self.is_running() { self.seed.take() } else { None }
    }

    pub(crate) fn drop_seed(&mut self) {
        self.seed = None;
    }

    fn is_running(&self) -> bool {
        self.is_asked_for && !self.is_over
    }
}
