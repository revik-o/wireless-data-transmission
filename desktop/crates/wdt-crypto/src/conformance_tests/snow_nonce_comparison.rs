use super::raw_snow_state_with_fixed_ephemeral;
use super::vector_loader::{bytes_of, hex_to_bytes, read_cases, text_of};
use crate::{NoiseRole, StaticKeyPair};

const COUNTERS: [u64; 8] = [0, 1, 255, 65_536, 4_294_967_296, 1 << 53, 1 << 63, u64::MAX - 1];

fn finished_pair(case: &serde_json::Value) -> (snow::HandshakeState, snow::HandshakeState) {
    let prologue = hex_to_bytes(text_of(case, "prologueHex"));
    let mut states = [NoiseRole::Initiator, NoiseRole::Responder].map(|role| {
        let (static_member, ephemeral_member) = match role {
            NoiseRole::Initiator => ("initiatorStaticPrivateKeyHex", "initiatorEphemeralPrivateKeyHex"),
            NoiseRole::Responder => ("responderStaticPrivateKeyHex", "responderEphemeralPrivateKeyHex"),
        };
        let static_key_pair = StaticKeyPair::from_private_key(&bytes_of(text_of(case, static_member))).unwrap();
        raw_snow_state_with_fixed_ephemeral(
            role,
            &static_key_pair,
            &prologue,
            &hex_to_bytes(text_of(case, ephemeral_member)),
        )
    });
    let mut buffer = vec![0_u8; 65_535];
    let mut received = vec![0_u8; 65_535];
    for index in 0..3 {
        let (writer, reader) = if index == 1 { (1, 0) } else { (0, 1) };
        let intent = hex_to_bytes(text_of(case, "connectionIntentPayloadHex"));
        let payload: &[u8] = if index == 2 { &intent } else { &[] };
        let written = states[writer].write_message(payload, &mut buffer).unwrap();
        states[reader].read_message(&buffer[..written], &mut received).unwrap();
    }
    let [initiator, responder] = states;
    (initiator, responder)
}

#[test]
#[allow(clippy::disallowed_methods)]
fn our_counter_produces_the_same_frames_as_snow_for_the_same_nonces() {
    let case = &read_cases("noise/handshakes.json")[0];
    let (mut raw_initiator, _) = finished_pair(case);
    let (stateless_initiator, _) = finished_pair(case);
    let stateless_transport = stateless_initiator.into_stateless_transport_mode().unwrap();
    let (initiator_to_responder_key, _) = raw_initiator.dangerously_get_raw_split();
    let plaintext = b"WDT nonce comparison";

    for counter in COUNTERS {
        let mut snow_frame = vec![0_u8; plaintext.len() + 16];
        let written = stateless_transport
            .write_message(counter, plaintext, &mut snow_frame)
            .unwrap();
        snow_frame.truncate(written);

        let our_frame = crate::TransportCipher::from_key(&initiator_to_responder_key)
            .unwrap()
            .starting_at(counter)
            .seal(plaintext)
            .unwrap();

        assert_eq!(our_frame, snow_frame, "counter {counter}");
    }
}
