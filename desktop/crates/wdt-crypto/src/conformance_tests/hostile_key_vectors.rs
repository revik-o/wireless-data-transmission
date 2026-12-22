use std::sync::Arc;

use snow::params::DHChoice;
use snow::resolvers::CryptoResolver;

use super::vector_loader::{bytes_of, hex_to_bytes, read_cases, text_of};
use crate::LowercaseHex;
use crate::checked_crypto_resolver::CheckedCryptoResolver;
use crate::diffie_hellman_audit::DiffieHellmanAudit;
use crate::{CryptoError, NoiseHandshake, NoiseRole, StaticKeyPair};

fn token_text(operation_number: u8) -> &'static str {
    match operation_number {
        1 => "ee",
        2 => "es",
        3 => "se",
        _ => "none",
    }
}

fn run_diffie_hellman_case(case: &serde_json::Value) {
    let name = text_of(case, "name");
    let audit = Arc::new(DiffieHellmanAudit::default());
    let resolver = CheckedCryptoResolver::reporting_to(Arc::clone(&audit));
    let mut diffie_hellman = resolver.resolve_dh(&DHChoice::Curve25519).unwrap();
    diffie_hellman.set(&hex_to_bytes(text_of(case, "privateKeyHex")));
    let mut shared_secret = [0_u8; 32];

    let outcome = diffie_hellman.dh(&hex_to_bytes(text_of(case, "publicKeyHex")), &mut shared_secret);

    if text_of(case, "expectedOutcome") == "accepted" {
        assert!(outcome.is_ok(), "{name}");
        assert_eq!(
            LowercaseHex::encode(&shared_secret),
            text_of(case, "expectedSharedSecretHex"),
            "{name}"
        );
    } else {
        assert!(outcome.is_err(), "{name}");
        let failure = audit.failure().unwrap();
        assert_eq!(
            CryptoError::from(failure.kind).failure_kind(),
            case["expectedFailureKind"].as_str(),
            "{name}"
        );
    }
}

fn responder_for(case: &serde_json::Value) -> NoiseHandshake {
    let static_key_pair =
        StaticKeyPair::from_private_key(&bytes_of(text_of(case, "responderStaticPrivateKeyHex"))).unwrap();
    NoiseHandshake::with_fixed_ephemeral_key(
        NoiseRole::Responder,
        &static_key_pair,
        &hex_to_bytes(text_of(case, "prologueHex")),
        &hex_to_bytes(text_of(case, "responderEphemeralPrivateKeyHex")),
    )
    .unwrap()
}

fn initiator_for(case: &serde_json::Value) -> NoiseHandshake {
    let static_key_pair = StaticKeyPair::from_private_key(&[0x42; 32]).unwrap();
    NoiseHandshake::with_fixed_ephemeral_key(
        NoiseRole::Initiator,
        &static_key_pair,
        &hex_to_bytes(text_of(case, "prologueHex")),
        &hex_to_bytes(text_of(case, "initiatorEphemeralPrivateKeyHex")),
    )
    .unwrap()
}

fn run_handshake_case(case: &serde_json::Value) {
    let name = text_of(case, "name");
    let received = hex_to_bytes(text_of(case, "receivedMessageHex"));
    let (mut handshake, failing_operation_is_read) = match text_of(case, "role") {
        "initiator" => {
            let mut initiator = initiator_for(case);
            let message_one = initiator.write_message(&[]).unwrap();
            assert_eq!(
                LowercaseHex::encode(&message_one),
                text_of(case, "sentMessageOneHex"),
                "{name}"
            );
            (initiator, true)
        }
        _ if case["receivedMessageNumber"] == 3 => {
            let mut responder = responder_for(case);
            responder
                .read_message(&hex_to_bytes(text_of(case, "receivedMessageOneHex")))
                .unwrap();
            let message_two = responder.write_message(&[]).unwrap();
            assert_eq!(
                LowercaseHex::encode(&message_two),
                text_of(case, "sentMessageTwoHex"),
                "{name}"
            );
            (responder, true)
        }
        _ => {
            let mut responder = responder_for(case);
            responder.read_message(&received).unwrap();
            (responder, false)
        }
    };

    let outcome = if failing_operation_is_read {
        handshake.read_message(&received)
    } else {
        handshake.write_message(&[])
    };

    assert_eq!(
        text_of(case, "expectedFailingOperation") == "read",
        failing_operation_is_read,
        "{name}"
    );
    assert_eq!(
        outcome.unwrap_err().failure_kind(),
        case["expectedFailureKind"].as_str(),
        "{name}"
    );
    let failure = handshake.audit().failure().unwrap();
    assert_eq!(
        token_text(failure.operation_number),
        text_of(case, "expectedFailingToken"),
        "{name}"
    );
    assert!(
        matches!(handshake.read_message(&received), Err(CryptoError::HandshakeOutOfOrder)),
        "{name}"
    );
}

#[test]
fn every_hostile_public_key_case_fails_at_its_step_with_its_kind() {
    let cases = read_cases("noise/hostile-public-keys.json");
    let (diffie_hellman_cases, handshake_cases): (Vec<_>, Vec<_>) =
        cases.iter().partition(|case| text_of(case, "kind") == "diffieHellman");
    assert_eq!((diffie_hellman_cases.len(), handshake_cases.len()), (20, 68));
    for case in diffie_hellman_cases {
        run_diffie_hellman_case(case);
    }
    for case in handshake_cases {
        run_handshake_case(case);
    }
}
