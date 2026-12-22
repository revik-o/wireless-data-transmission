const PREFIX: &[u8] = b"WDT/2 prologue";
const PREAMBLE_LENGTH: usize = 8;

pub struct HandshakePrologue;

impl HandshakePrologue {
    pub fn compose(initiator_preamble: &[u8; PREAMBLE_LENGTH], responder_preamble: &[u8; PREAMBLE_LENGTH]) -> Vec<u8> {
        [PREFIX, initiator_preamble, responder_preamble].concat()
    }
}

#[cfg(test)]
mod tests {
    use super::HandshakePrologue;

    #[test]
    fn places_the_initiator_preamble_before_the_responder_preamble() {
        let prologue = HandshakePrologue::compose(&[1; 8], &[2; 8]);

        assert_eq!(&prologue[..14], b"WDT/2 prologue");
        assert_eq!(&prologue[14..22], &[1; 8]);
        assert_eq!(&prologue[22..], &[2; 8]);
    }
}
