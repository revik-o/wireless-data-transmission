#![no_main]

use libfuzzer_sys::fuzz_target;
use wdt_protocol::{ControlMessage, Record, SessionKind};

fuzz_target!(|plaintext: &[u8]| {
    let Ok(record) = Record::decode(plaintext) else {
        return;
    };
    assert_eq!(record.encode().ok().as_deref(), Some(plaintext));
    let _ = record.is_allowed_on(SessionKind::TransferStream);
    if let Record::ControlMessage { body } = &record {
        let _ = ControlMessage::decode(body);
    }
});
