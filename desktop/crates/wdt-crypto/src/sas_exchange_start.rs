use crate::{SasCommitmentValue, SasInitiator, SasResponder};

pub enum SasExchangeStart {
    Initiator(SasInitiator),
    Responder {
        exchange: SasResponder,
        commitment: SasCommitmentValue,
    },
}
