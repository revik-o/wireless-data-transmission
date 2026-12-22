use super::vector_loader::{bytes_of, hex_to_bytes, read_cases, read_file, text_of};
use crate::LowercaseHex;
use crate::{CryptoError, TransportCipher};

fn cipher_at(counter: &str) -> TransportCipher {
    let key_file = read_file("noise/transport-nonces.json");
    TransportCipher::from_key(&bytes_of(text_of(&key_file, "keyHex")))
        .unwrap()
        .starting_at(counter.parse().unwrap())
}

fn open_outcome(cipher: &mut TransportCipher, ciphertext_hex: &str) -> Result<Vec<u8>, CryptoError> {
    cipher.open(&hex_to_bytes(ciphertext_hex))
}

#[test]
fn every_transport_nonce_case_behaves_as_written() {
    let cases = read_cases("noise/transport-nonces.json");
    assert_eq!(cases.len(), 13);
    for case in &cases {
        let name = text_of(case, "name");
        match text_of(case, "operation") {
            "sealAndOpen" => {
                let counter = text_of(case, "counter");
                let plaintext = hex_to_bytes(text_of(case, "plaintextHex"));
                let sealed = cipher_at(counter).seal(&plaintext).unwrap();
                assert_eq!(LowercaseHex::encode(&sealed), text_of(case, "ciphertextHex"), "{name}");
                assert_eq!(
                    open_outcome(&mut cipher_at(counter), text_of(case, "ciphertextHex")).unwrap(),
                    plaintext
                );
            }
            "seal" => {
                let outcome = cipher_at(text_of(case, "counter")).seal(&hex_to_bytes(text_of(case, "plaintextHex")));
                assert_eq!(
                    outcome.unwrap_err().failure_kind(),
                    Some(text_of(case, "expected")),
                    "{name}"
                );
            }
            "open" => {
                let outcome = open_outcome(&mut cipher_at(text_of(case, "counter")), text_of(case, "ciphertextHex"));
                assert_eq!(
                    outcome.unwrap_err().failure_kind(),
                    Some(text_of(case, "expected")),
                    "{name}"
                );
            }
            "openSequence" => {
                let mut cipher = cipher_at(text_of(case, "startCounter"));
                for frame in case["frames"].as_array().unwrap() {
                    let outcome = open_outcome(&mut cipher, text_of(frame, "ciphertextHex"));
                    match text_of(frame, "expected") {
                        "valid" => assert_eq!(
                            LowercaseHex::encode(&outcome.unwrap()),
                            text_of(frame, "plaintextHex"),
                            "{name}"
                        ),
                        expected => assert_eq!(outcome.unwrap_err().failure_kind(), Some(expected), "{name}"),
                    }
                }
            }
            operation => panic!("unknown operation {operation}"),
        }
    }
}
