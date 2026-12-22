use crate::test_support::read_vector_cases;
use crate::{ConnectionIntent, SessionError};

#[test]
fn every_connection_intent_case_ends_as_the_vector_says() {
    let cases = read_vector_cases("noise/connection-intent.json");
    assert_eq!(cases.len(), 15);
    for case in &cases {
        let name = case["name"].as_str().unwrap();
        let outcome = ConnectionIntent::decode(case["json"].as_str().unwrap().as_bytes());
        match (case["expected"].as_str().unwrap(), outcome) {
            ("valid", Ok(_)) => {}
            ("handshakePayloadInvalid", Err(SessionError::Handshake(kind))) => {
                assert_eq!(kind.wire_name(), "handshakePayloadInvalid", "{name}");
            }
            ("handshakeMessageLength", Err(SessionError::Handshake(kind))) => {
                assert_eq!(kind.wire_name(), "handshakeMessageLength", "{name}");
            }
            (expected, outcome) => panic!("{name}: expected {expected}, got {outcome:?}"),
        }
    }
}
