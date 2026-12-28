use crate::{SasCode, SasNonceValue};

pub struct SasOpening {
    pub responder_nonce: SasNonceValue,
    pub code: SasCode,
}
