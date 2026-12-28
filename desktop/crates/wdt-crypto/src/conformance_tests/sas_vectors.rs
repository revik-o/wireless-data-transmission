use super::vector_loader::{bytes_of, hex_to_bytes, read_cases, read_file, text_of};
use crate::sas_code::SAS_CONTEXT_LABEL;
use crate::sas_commitment_value::SAS_COMMITMENT_LABEL;
use crate::{HkdfSha256, LowercaseHex, NoiseRole, SasExchangeSeed, SasExchangeStart};

#[test]
fn hkdf_reproduces_every_rfc_5869_case() {
    let cases = read_cases("sas/hkdf-rfc5869.json");
    assert_eq!(cases.len(), 3);
    for case in cases {
        let derived = HkdfSha256::derive(
            &hex_to_bytes(text_of(&case, "inputKeyMaterialHex")),
            &hex_to_bytes(text_of(&case, "saltHex")),
            &hex_to_bytes(text_of(&case, "infoHex")),
            usize::try_from(case["length"].as_u64().unwrap()).unwrap(),
        )
        .unwrap();

        assert_eq!(
            LowercaseHex::encode(&derived),
            text_of(&case, "outputKeyMaterialHex"),
            "{}",
            case["name"]
        );
    }
}

#[test]
fn both_labels_are_the_bytes_of_the_vector_file() {
    let file = read_file("sas/codes.json");
    let derivation = &file["derivation"];

    assert_eq!(
        LowercaseHex::encode(SAS_COMMITMENT_LABEL),
        text_of(derivation, "commitmentLabelHex")
    );
    assert_eq!(LowercaseHex::encode(SAS_CONTEXT_LABEL), text_of(derivation, "infoHex"));
}

#[test]
fn every_exchange_gives_the_commitment_and_on_both_sides_the_code_of_its_case() {
    let cases = read_cases("sas/codes.json");
    assert_eq!(cases.len(), 12);
    for case in cases {
        let name = text_of(&case, "name");
        let handshake_hash: [u8; 32] = bytes_of(text_of(&case, "handshakeHashHex"));
        let responder_nonce: [u8; 32] = bytes_of(text_of(&case, "responderNonceHex"));
        let initiator_nonce: [u8; 32] = bytes_of(text_of(&case, "initiatorNonceHex"));
        let seed = |role| SasExchangeSeed::new(handshake_hash, role);

        let Ok(SasExchangeStart::Responder { exchange, commitment }) =
            seed(NoiseRole::Responder).start_with_fixed_nonce(responder_nonce)
        else {
            panic!("{name}: no commitment");
        };
        let Ok(SasExchangeStart::Initiator(initiator)) =
            seed(NoiseRole::Initiator).start_with_fixed_nonce(initiator_nonce)
        else {
            panic!("{name}: no initiator side");
        };
        let awaiting_reveal = initiator.accept_commitment(commitment).unwrap();
        let sent_initiator_nonce = *awaiting_reveal.initiator_nonce().as_bytes();
        let opening = exchange.reveal(awaiting_reveal.initiator_nonce()).unwrap();
        let code = awaiting_reveal.check_reveal(&opening.responder_nonce).unwrap();
        let sas_bytes = HkdfSha256::derive(
            &[handshake_hash, responder_nonce, initiator_nonce].concat(),
            &[0; 32],
            SAS_CONTEXT_LABEL,
            8,
        )
        .unwrap();

        assert_eq!(
            LowercaseHex::encode(commitment.as_bytes()),
            text_of(&case, "commitmentHex"),
            "{name}"
        );
        assert_eq!(sent_initiator_nonce, initiator_nonce, "{name}");
        assert_eq!(opening.responder_nonce.as_bytes(), &responder_nonce, "{name}");
        assert_eq!(
            LowercaseHex::encode(&sas_bytes),
            text_of(&case, "sasBytesHex"),
            "{name}"
        );
        assert!(opening.code == code, "{name}");
        assert_eq!(u64::from(code.number()), case["sasNumber"].as_u64().unwrap(), "{name}");
        assert_eq!(code.digits(), text_of(&case, "code"), "{name}");
        assert_eq!(code.display_with_space(), text_of(&case, "displayWithSpace"));
        assert_eq!(code.display_with_hyphen(), text_of(&case, "displayWithHyphen"));
    }
}
