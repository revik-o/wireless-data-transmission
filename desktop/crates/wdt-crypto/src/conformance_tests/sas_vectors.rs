use super::vector_loader::{hex_to_bytes, read_cases, text_of};
use crate::LowercaseHex;
use crate::{HkdfSha256, SasCode};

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
fn every_handshake_hash_gives_its_six_digit_code() {
    let cases = read_cases("sas/codes.json");
    assert_eq!(cases.len(), 8);
    for case in cases {
        let handshake_hash = hex_to_bytes(text_of(&case, "handshakeHashHex"));

        let sas_bytes = HkdfSha256::derive(&handshake_hash, &[0; 32], b"WDT SAS v1", 8).unwrap();
        let code = SasCode::from_handshake_hash(&handshake_hash).unwrap();

        assert_eq!(
            LowercaseHex::encode(&sas_bytes),
            text_of(&case, "sasBytesHex"),
            "{}",
            case["name"]
        );
        assert_eq!(u64::from(code.number()), case["sasNumber"].as_u64().unwrap());
        assert_eq!(code.digits(), text_of(&case, "code"));
        assert_eq!(code.display_with_space(), text_of(&case, "displayWithSpace"));
        assert_eq!(code.display_with_hyphen(), text_of(&case, "displayWithHyphen"));
    }
}
