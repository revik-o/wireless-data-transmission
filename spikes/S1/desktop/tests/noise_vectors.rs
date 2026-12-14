use serde::Deserialize;
use snow::{Builder, HandshakeState};
use wdt_spike_s1::contract::NOISE_PROTOCOL_NAME;
use wdt_spike_s1::hexadecimal::{decode, encode_lowercase};

const HANDSHAKE_MESSAGE_COUNT: usize = 3;
const BUFFER_BYTES: usize = 65535;

#[derive(Deserialize)]
struct VectorFile {
    vectors: Vec<Vector>,
}

#[derive(Deserialize)]
struct Vector {
    #[serde(alias = "name")]
    protocol_name: String,
    init_prologue: String,
    init_static: String,
    init_ephemeral: String,
    resp_prologue: String,
    resp_static: String,
    resp_ephemeral: String,
    handshake_hash: String,
    messages: Vec<VectorMessage>,
}

#[derive(Deserialize)]
struct VectorMessage {
    payload: String,
    ciphertext: String,
}

fn load_vectors(contents: &str) -> Vec<Vector> {
    serde_json::from_str::<VectorFile>(contents)
        .unwrap()
        .vectors
}

fn build_state(
    is_initiator: bool,
    prologue: &str,
    static_key: &str,
    ephemeral_key: &str,
) -> HandshakeState {
    let prologue_bytes = decode(prologue).unwrap();
    let static_key_bytes = decode(static_key).unwrap();
    let ephemeral_key_bytes = decode(ephemeral_key).unwrap();
    let builder = Builder::new(NOISE_PROTOCOL_NAME.parse().unwrap())
        .prologue(&prologue_bytes)
        .unwrap()
        .local_private_key(&static_key_bytes)
        .unwrap()
        .fixed_ephemeral_key_for_testing_only(&ephemeral_key_bytes);
    if is_initiator {
        builder.build_initiator().unwrap()
    } else {
        builder.build_responder().unwrap()
    }
}

fn verify_vector(vector: &Vector) {
    assert_eq!(vector.protocol_name, NOISE_PROTOCOL_NAME);
    let mut initiator = build_state(
        true,
        &vector.init_prologue,
        &vector.init_static,
        &vector.init_ephemeral,
    );
    let mut responder = build_state(
        false,
        &vector.resp_prologue,
        &vector.resp_static,
        &vector.resp_ephemeral,
    );
    let mut ciphertext = vec![0u8; BUFFER_BYTES];
    let mut plaintext = vec![0u8; BUFFER_BYTES];
    for message in vector
        .messages
        .iter()
        .take(HANDSHAKE_MESSAGE_COUNT)
        .enumerate()
    {
        let (message_index, expected) = message;
        let (writer, reader) = if message_index % 2 == 0 {
            (&mut initiator, &mut responder)
        } else {
            (&mut responder, &mut initiator)
        };
        let payload = decode(&expected.payload).unwrap();
        let written = writer.write_message(&payload, &mut ciphertext).unwrap();
        assert_eq!(
            encode_lowercase(&ciphertext[..written]),
            expected.ciphertext,
            "handshake message {message_index} ciphertext"
        );
        let read = reader
            .read_message(&ciphertext[..written], &mut plaintext)
            .unwrap();
        assert_eq!(&plaintext[..read], payload.as_slice());
    }
    assert!(initiator.is_handshake_finished());
    assert!(responder.is_handshake_finished());
    assert_eq!(
        encode_lowercase(initiator.get_handshake_hash()),
        vector.handshake_hash
    );
    assert_eq!(
        encode_lowercase(responder.get_handshake_hash()),
        vector.handshake_hash
    );
    let mut initiator_transport = initiator.into_transport_mode().unwrap();
    let mut responder_transport = responder.into_transport_mode().unwrap();
    for message in vector
        .messages
        .iter()
        .enumerate()
        .skip(HANDSHAKE_MESSAGE_COUNT)
    {
        let (message_index, expected) = message;
        let (writer, reader) = if message_index % 2 == 0 {
            (&mut initiator_transport, &mut responder_transport)
        } else {
            (&mut responder_transport, &mut initiator_transport)
        };
        let payload = decode(&expected.payload).unwrap();
        let written = writer.write_message(&payload, &mut ciphertext).unwrap();
        assert_eq!(
            encode_lowercase(&ciphertext[..written]),
            expected.ciphertext,
            "transport message {message_index} ciphertext"
        );
        let read = reader
            .read_message(&ciphertext[..written], &mut plaintext)
            .unwrap();
        assert_eq!(&plaintext[..read], payload.as_slice());
    }
}

#[test]
fn cacophony_vector_for_xx_25519_chachapoly_sha256_matches_snow() {
    let vectors = load_vectors(include_str!(
        "vectors/cacophony-xx-25519-chachapoly-sha256.json"
    ));

    assert_eq!(vectors.len(), 1);
    vectors.iter().for_each(verify_vector);
}

#[test]
fn noise_c_vector_for_xx_25519_chachapoly_sha256_matches_snow() {
    let vectors = load_vectors(include_str!(
        "vectors/noise-c-xx-25519-chachapoly-sha256.json"
    ));

    assert_eq!(vectors.len(), 1);
    vectors.iter().for_each(verify_vector);
}
