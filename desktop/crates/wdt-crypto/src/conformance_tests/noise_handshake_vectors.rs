use super::vector_loader::{bytes_of, hex_to_bytes, read_cases, text_of};
use crate::{DeviceFingerprint, LowercaseHex};
use crate::{HandshakePrologue, NoiseHandshake, NoiseRole, SasCode, StaticKeyPair};

fn handshake_for(case: &serde_json::Value, role: NoiseRole, prologue: &[u8]) -> NoiseHandshake {
    let (static_member, ephemeral_member) = match role {
        NoiseRole::Initiator => ("initiatorStaticPrivateKeyHex", "initiatorEphemeralPrivateKeyHex"),
        NoiseRole::Responder => ("responderStaticPrivateKeyHex", "responderEphemeralPrivateKeyHex"),
    };
    let static_key_pair = StaticKeyPair::from_private_key(&bytes_of(text_of(case, static_member))).unwrap();
    NoiseHandshake::with_fixed_ephemeral_key(
        role,
        &static_key_pair,
        prologue,
        &hex_to_bytes(text_of(case, ephemeral_member)),
    )
    .unwrap()
}

#[test]
fn every_fixed_key_handshake_reproduces_its_messages_hash_code_and_transport_frames() {
    let cases = read_cases("noise/handshakes.json");
    assert_eq!(cases.len(), 6);
    for case in &cases {
        let name = text_of(case, "name");
        let prologue = HandshakePrologue::compose(
            &bytes_of(text_of(case, "initiatorPreambleHex")),
            &bytes_of(text_of(case, "responderPreambleHex")),
        );
        assert_eq!(LowercaseHex::encode(&prologue), text_of(case, "prologueHex"), "{name}");
        let mut initiator = handshake_for(case, NoiseRole::Initiator, &prologue);
        let mut responder = handshake_for(case, NoiseRole::Responder, &prologue);
        let intent = hex_to_bytes(text_of(case, "connectionIntentPayloadHex"));

        let message_one = initiator.write_message(&[]).unwrap();
        assert_eq!(
            LowercaseHex::encode(&message_one),
            text_of(case, "messageOneHex"),
            "{name}"
        );
        assert_eq!(responder.read_message(&message_one).unwrap(), Vec::<u8>::new());
        let message_two = responder.write_message(&[]).unwrap();
        assert_eq!(
            LowercaseHex::encode(&message_two),
            text_of(case, "messageTwoHex"),
            "{name}"
        );
        assert_eq!(initiator.read_message(&message_two).unwrap(), Vec::<u8>::new());
        assert_eq!(
            LowercaseHex::encode(&initiator.remote_static_public_key().unwrap()),
            text_of(case, "responderStaticPublicKeyHex")
        );
        let message_three = initiator.write_message(&intent).unwrap();
        assert_eq!(
            LowercaseHex::encode(&message_three),
            text_of(case, "messageThreeHex"),
            "{name}"
        );
        assert_eq!(responder.read_message(&message_three).unwrap(), intent);
        assert_eq!(
            case["messageLengths"],
            serde_json::json!([message_one.len(), message_two.len(), message_three.len()])
        );

        assert!(initiator.is_finished() && responder.is_finished());
        let observed_responder_key = initiator.remote_static_public_key().unwrap();
        let observed_initiator_key = responder.remote_static_public_key().unwrap();
        assert_eq!(
            DeviceFingerprint::of_public_key(&observed_initiator_key).to_lowercase_hex(),
            text_of(case, "initiatorDeviceFingerprint")
        );
        assert_eq!(
            DeviceFingerprint::of_public_key(&observed_responder_key).to_lowercase_hex(),
            text_of(case, "responderDeviceFingerprint")
        );
        let initiator_session = initiator.into_session().unwrap();
        let responder_session = responder.into_session().unwrap();
        assert_eq!(
            LowercaseHex::encode(initiator_session.handshake_hash()),
            text_of(case, "handshakeHashHex")
        );
        assert_eq!(initiator_session.handshake_hash(), responder_session.handshake_hash());
        assert_eq!(
            LowercaseHex::encode(initiator_session.remote_static_public_key()),
            text_of(case, "responderStaticPublicKeyHex")
        );
        assert_eq!(
            LowercaseHex::encode(responder_session.remote_static_public_key()),
            text_of(case, "initiatorStaticPublicKeyHex")
        );
        let code: SasCode = initiator_session.sas_code().unwrap();
        assert_eq!(code.digits(), text_of(case, "sasCode"), "{name}");
        assert!(responder_session.sas_code().unwrap() == code);

        let (mut initiator_send, mut initiator_receive) = initiator_session.into_ciphers();
        let (mut responder_send, mut responder_receive) = responder_session.into_ciphers();
        for record in case["transportRecords"].as_array().unwrap() {
            let (sender, receiver) = match text_of(record, "direction") {
                "initiatorToResponder" => (&mut initiator_send, &mut responder_receive),
                _ => (&mut responder_send, &mut initiator_receive),
            };
            let plaintext = hex_to_bytes(text_of(record, "recordHex"));
            let ciphertext = sender.seal(&plaintext).unwrap();
            let frame = [
                u16::try_from(ciphertext.len()).unwrap().to_be_bytes().to_vec(),
                ciphertext.clone(),
            ]
            .concat();
            assert_eq!(LowercaseHex::encode(&frame), text_of(record, "frameHex"), "{name}");
            assert_eq!(receiver.open(&ciphertext).unwrap(), plaintext);
        }
    }
}
