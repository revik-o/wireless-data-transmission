use wdt_spike_s1::hexadecimal::{decode, encode_lowercase};
use wdt_spike_s1::in_memory_handshake::drive_in_memory_handshake;
use wdt_spike_s1::noise_handshake::configured_builder;

const INITIATOR_STATIC_PRIVATE_KEY: &str =
    "e61ef9919cde45dd5f82166404bd08e38bceb5dfdfded0a34c8df7ed542214d1";
const INITIATOR_EPHEMERAL_PRIVATE_KEY: &str =
    "893e28b9dc6ca8d611ab664754b8ceb7bac5117349a4439a6b0569da977c464a";
const RESPONDER_STATIC_PRIVATE_KEY: &str =
    "4a3acbfdb163dec651dfa3194dece676d437029c62a408b4c5ea9114246e4893";
const RESPONDER_EPHEMERAL_PRIVATE_KEY: &str =
    "bbdb4cdbd309f1a1f2e1456967fe288cadd6f712d65dc7b7793d5e63da6b375b";
const EXPECTED_HANDSHAKE_HASH: &str =
    "57d44ff0cc9b2f5d043acabe138422033bb63a6ff4900656a2590734ba9b4ce3";

#[test]
fn contract_handshake_with_fixed_keys_produces_the_known_handshake_hash() {
    let initiator_static = decode(INITIATOR_STATIC_PRIVATE_KEY).unwrap();
    let initiator_ephemeral = decode(INITIATOR_EPHEMERAL_PRIVATE_KEY).unwrap();
    let responder_static = decode(RESPONDER_STATIC_PRIVATE_KEY).unwrap();
    let responder_ephemeral = decode(RESPONDER_EPHEMERAL_PRIVATE_KEY).unwrap();
    let initiator = configured_builder(&initiator_static)
        .unwrap()
        .fixed_ephemeral_key_for_testing_only(&initiator_ephemeral)
        .build_initiator()
        .unwrap();
    let responder = configured_builder(&responder_static)
        .unwrap()
        .fixed_ephemeral_key_for_testing_only(&responder_ephemeral)
        .build_responder()
        .unwrap();

    let completed_handshake = drive_in_memory_handshake(initiator, responder).unwrap();

    assert_eq!(
        encode_lowercase(&completed_handshake.handshake_hash),
        EXPECTED_HANDSHAKE_HASH
    );
}
