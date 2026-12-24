#![no_main]

use libfuzzer_sys::fuzz_target;
use wdt_protocol::{ControlMessage, ProtocolError};

type ControlMessageDecoder = fn(&[u8]) -> Result<ControlMessage, ProtocolError>;

fuzz_target!(|body: &[u8]| {
    let decoders: [ControlMessageDecoder; 2] =
        [ControlMessage::decode_first_record_of_responder, ControlMessage::decode];
    for decode in decoders {
        if let Ok(message) = decode(body) {
            assert_round_trip(&message, decode);
        }
    }
});

fn assert_round_trip(message: &ControlMessage, decode: ControlMessageDecoder) {
    let encoded = message.encode();
    assert!(encoded.is_ok(), "a decoded message must encode: {encoded:?}");
    if let Ok(encoded) = encoded {
        assert_eq!(decode(&encoded).ok().as_ref(), Some(message));
    }
}
