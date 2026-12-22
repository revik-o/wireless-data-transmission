use super::raw_snow_state_with_fixed_ephemeral;
use super::vector_loader::{bytes_of, hex_to_bytes, read_cases, text_of};
use crate::LowercaseHex;
use crate::{NoiseRole, StaticKeyPair, TransportCipher};

fn message_hex(vector: &serde_json::Value, index: usize, member: &str) -> Vec<u8> {
    hex_to_bytes(text_of(&vector["messages"][index], member))
}

#[test]
#[allow(clippy::disallowed_methods)]
fn both_roles_reproduce_every_official_vector_through_the_checked_resolver() {
    let cases = read_cases("noise/official-noise-vectors.json");
    assert_eq!(cases.len(), 2);
    for case in &cases {
        let vector = &case["vector"];
        let initiator_prologue = hex_to_bytes(text_of(vector, "init_prologue"));
        let responder_prologue = hex_to_bytes(text_of(vector, "resp_prologue"));
        let initiator_static = StaticKeyPair::from_private_key(&bytes_of(text_of(vector, "init_static"))).unwrap();
        let responder_static = StaticKeyPair::from_private_key(&bytes_of(text_of(vector, "resp_static"))).unwrap();
        let mut initiator = raw_snow_state_with_fixed_ephemeral(
            NoiseRole::Initiator,
            &initiator_static,
            &initiator_prologue,
            &hex_to_bytes(text_of(vector, "init_ephemeral")),
        );
        let mut responder = raw_snow_state_with_fixed_ephemeral(
            NoiseRole::Responder,
            &responder_static,
            &responder_prologue,
            &hex_to_bytes(text_of(vector, "resp_ephemeral")),
        );

        let mut buffer = vec![0_u8; 65_535];
        let mut received = vec![0_u8; 65_535];
        for index in 0..3 {
            let payload = message_hex(vector, index, "payload");
            let expected_message = message_hex(vector, index, "ciphertext");
            let (writer, reader) = if index == 1 {
                (&mut responder, &mut initiator)
            } else {
                (&mut initiator, &mut responder)
            };
            let written = writer.write_message(&payload, &mut buffer).unwrap();
            assert_eq!(buffer[..written], expected_message[..], "handshake message {index}");
            let read = reader.read_message(&buffer[..written], &mut received).unwrap();
            assert_eq!(received[..read], payload[..]);
        }

        assert_eq!(
            LowercaseHex::encode(initiator.get_handshake_hash()),
            text_of(vector, "handshake_hash")
        );
        assert_eq!(
            LowercaseHex::encode(responder.get_handshake_hash()),
            text_of(vector, "handshake_hash")
        );
        let (initiator_to_responder_key, responder_to_initiator_key) = initiator.dangerously_get_raw_split();
        let mut initiator_sender = TransportCipher::from_key(&initiator_to_responder_key).unwrap();
        let mut responder_sender = TransportCipher::from_key(&responder_to_initiator_key).unwrap();
        for index in 3..6 {
            let sender = if index == 4 {
                &mut initiator_sender
            } else {
                &mut responder_sender
            };
            let sealed = sender.seal(&message_hex(vector, index, "payload")).unwrap();
            assert_eq!(
                sealed,
                message_hex(vector, index, "ciphertext"),
                "transport message {index}"
            );
        }
    }
}
