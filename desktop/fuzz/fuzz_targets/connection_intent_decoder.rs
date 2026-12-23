#![no_main]

use libfuzzer_sys::fuzz_target;
use wdt_session::ConnectionIntent;

fuzz_target!(|payload: &[u8]| {
    let Ok(intent) = ConnectionIntent::decode(payload) else {
        return;
    };
    let encoded = intent.encode();
    assert!(encoded.is_ok(), "a decoded intent must encode: {encoded:?}");
    if let Ok(encoded) = encoded {
        assert_eq!(ConnectionIntent::decode(&encoded).ok(), Some(intent));
    }
});
