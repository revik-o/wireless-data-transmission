use super::vector_loader::{bytes_of, read_cases, text_of};
use crate::{CryptoError, NoiseRole, SasCommitmentValue, SasExchangeSeed, SasExchangeStart, SasNonceValue};

#[test]
fn the_initiator_accepts_only_the_reveal_that_opens_the_commitment_for_its_own_hash() {
    let cases = read_cases("sas/commitment-checks.json");
    let mut accepted_count = 0;
    let mut refused_count = 0;
    for case in cases {
        let name = text_of(&case, "name");
        let seed = SasExchangeSeed::new(bytes_of(text_of(&case, "handshakeHashHex")), NoiseRole::Initiator);
        let Ok(SasExchangeStart::Initiator(initiator)) = seed.start() else {
            panic!("{name}: no initiator side");
        };
        let commitment = SasCommitmentValue::from_bytes(bytes_of(text_of(&case, "commitmentHex")));
        let awaiting_reveal = initiator.accept_commitment(commitment).unwrap();

        let outcome = awaiting_reveal.check_reveal(&SasNonceValue::from_bytes(bytes_of(text_of(
            &case,
            "responderNonceHex",
        ))));

        match text_of(&case, "expected") {
            "valid" => {
                assert!(outcome.is_ok(), "{name}");
                accepted_count += 1;
            }
            "refused" => {
                assert!(matches!(outcome, Err(CryptoError::SasCommitmentMismatch)), "{name}");
                refused_count += 1;
            }
            other => panic!("{name}: unknown expectation {other}"),
        }
    }
    assert_eq!((accepted_count, refused_count), (2, 10));
}
