use std::collections::HashSet;
use std::sync::Arc;
use std::sync::atomic::{AtomicUsize, Ordering};

use snow::types::Random;

use crate::{
    CryptoError, NoiseRole, SasAwaitingReveal, SasCode, SasCommitmentValue, SasExchangeSeed, SasExchangeStart,
    SasInitiator, SasNonceValue, SasOpening, SasResponder,
};

const HASH_WITH_THE_FIRST_DEVICE: [u8; 32] = [0x11; 32];
const HASH_WITH_THE_SECOND_DEVICE: [u8; 32] = [0x22; 32];
const NONCE_OF_THE_ATTACKER: [u8; 32] = [0xaa; 32];

struct FailingRandom;

impl Random for FailingRandom {
    fn try_fill_bytes(&mut self, _destination: &mut [u8]) -> Result<(), snow::Error> {
        Err(snow::Error::Rng)
    }
}

struct CountingRandom(Arc<AtomicUsize>);

impl Random for CountingRandom {
    fn try_fill_bytes(&mut self, destination: &mut [u8]) -> Result<(), snow::Error> {
        self.0.fetch_add(1, Ordering::SeqCst);
        destination.fill(0x5c);
        Ok(())
    }
}

trait AmbiguousWhenCloneable<Marker> {
    fn is_checked_by_compiling() {}
}

impl<Type: ?Sized> AmbiguousWhenCloneable<()> for Type {}

impl<Type: Clone> AmbiguousWhenCloneable<u8> for Type {}

fn honest_responder(handshake_hash: [u8; 32]) -> (SasResponder, SasCommitmentValue) {
    match SasExchangeSeed::new(handshake_hash, NoiseRole::Responder).start() {
        Ok(SasExchangeStart::Responder { exchange, commitment }) => (exchange, commitment),
        _ => panic!("the responder side did not commit"),
    }
}

fn initiator_of(start: Result<SasExchangeStart, CryptoError>) -> SasInitiator {
    match start {
        Ok(SasExchangeStart::Initiator(initiator)) => initiator,
        _ => panic!("no initiator side"),
    }
}

fn honest_initiator(handshake_hash: [u8; 32], commitment: SasCommitmentValue) -> SasAwaitingReveal {
    initiator_of(SasExchangeSeed::new(handshake_hash, NoiseRole::Initiator).start())
        .accept_commitment(commitment)
        .unwrap()
}

#[test]
fn as_initiator_towards_an_honest_responder_an_attacker_sees_no_code_before_fixing_a_nonce() {
    let fixed_responder = || {
        let seed = SasExchangeSeed::new(HASH_WITH_THE_FIRST_DEVICE, NoiseRole::Responder);
        let Ok(SasExchangeStart::Responder { exchange, commitment }) = seed.start_with_fixed_nonce([7; 32]) else {
            panic!("no commitment");
        };
        (exchange, commitment)
    };
    let (first_exchange, first_commitment) = fixed_responder();
    let (second_exchange, second_commitment) = fixed_responder();

    let first_opening = first_exchange
        .reveal(&SasNonceValue::from_bytes(NONCE_OF_THE_ATTACKER))
        .unwrap();
    let second_opening = second_exchange.reveal(&SasNonceValue::from_bytes([0xbb; 32])).unwrap();

    assert!(first_commitment == second_commitment);
    assert!(first_opening.code != second_opening.code);
}

#[test]
fn as_responder_towards_an_honest_initiator_an_attacker_commits_before_that_nonce_is_drawn() {
    let draw_count = Arc::new(AtomicUsize::new(0));
    let seed = SasExchangeSeed::new(HASH_WITH_THE_FIRST_DEVICE, NoiseRole::Initiator);
    let initiator = initiator_of(seed.start_with_random_source(Box::new(CountingRandom(Arc::clone(&draw_count)))));
    assert_eq!(draw_count.load(Ordering::SeqCst), 0);

    let awaiting_reveal = initiator
        .accept_commitment(SasCommitmentValue::from_bytes([0; 32]))
        .unwrap();

    assert_eq!(draw_count.load(Ordering::SeqCst), 1);
    assert_eq!(awaiting_reveal.initiator_nonce().as_bytes(), &[0x5c; 32]);
}

#[test]
fn as_responder_an_attacker_cannot_open_another_value_after_seeing_the_nonce_of_the_initiator() {
    for attempt in 0..=255_u8 {
        let (_, commitment) = honest_responder(HASH_WITH_THE_FIRST_DEVICE);
        let awaiting_reveal = honest_initiator(HASH_WITH_THE_FIRST_DEVICE, commitment);

        let outcome = awaiting_reveal.check_reveal(&SasNonceValue::from_bytes([attempt; 32]));

        assert!(matches!(outcome, Err(CryptoError::SasCommitmentMismatch)));
    }
}

#[test]
fn between_two_honest_devices_an_attacker_cannot_carry_a_commitment_and_reveal_across_sessions() {
    for (hash_of_the_source, hash_of_the_target) in [
        (HASH_WITH_THE_FIRST_DEVICE, HASH_WITH_THE_SECOND_DEVICE),
        (HASH_WITH_THE_SECOND_DEVICE, HASH_WITH_THE_FIRST_DEVICE),
    ] {
        let (source, commitment) = honest_responder(hash_of_the_source);
        let awaiting_reveal = honest_initiator(hash_of_the_target, commitment);
        let opening = source.reveal(awaiting_reveal.initiator_nonce()).unwrap();

        let outcome = awaiting_reveal.check_reveal(&opening.responder_nonce);

        assert!(matches!(outcome, Err(CryptoError::SasCommitmentMismatch)));
    }
}

#[test]
fn every_nonce_of_1000_exchanges_is_different() {
    let mut nonces = HashSet::new();
    for _ in 0..1_000 {
        let (responder, commitment) = honest_responder(HASH_WITH_THE_FIRST_DEVICE);
        let awaiting_reveal = honest_initiator(HASH_WITH_THE_FIRST_DEVICE, commitment);
        nonces.insert(*awaiting_reveal.initiator_nonce().as_bytes());
        let opening = responder.reveal(awaiting_reveal.initiator_nonce()).unwrap();
        nonces.insert(*opening.responder_nonce.as_bytes());
    }

    assert_eq!(nonces.len(), 2_000);
}

#[test]
fn a_failing_generator_is_a_typed_error_on_both_sides_and_gives_nothing() {
    let responder_seed = SasExchangeSeed::new(HASH_WITH_THE_FIRST_DEVICE, NoiseRole::Responder);
    let initiator_seed = SasExchangeSeed::new(HASH_WITH_THE_FIRST_DEVICE, NoiseRole::Initiator);
    let initiator = initiator_of(initiator_seed.start_with_random_source(Box::new(FailingRandom)));

    let committed = responder_seed.start_with_random_source(Box::new(FailingRandom));
    let accepted = initiator.accept_commitment(SasCommitmentValue::from_bytes([0; 32]));

    assert!(matches!(committed, Err(CryptoError::RandomGeneratorFailed)));
    assert!(matches!(accepted, Err(CryptoError::RandomGeneratorFailed)));
}

#[test]
fn every_step_of_the_exchange_consumes_a_value_that_cannot_be_copied() {
    let _: fn(SasResponder, &SasNonceValue) -> Result<SasOpening, CryptoError> = SasResponder::reveal;
    let _: fn(SasInitiator, SasCommitmentValue) -> Result<SasAwaitingReveal, CryptoError> =
        SasInitiator::accept_commitment;
    let _: fn(SasAwaitingReveal, &SasNonceValue) -> Result<SasCode, CryptoError> = SasAwaitingReveal::check_reveal;
    <SasResponder as AmbiguousWhenCloneable<_>>::is_checked_by_compiling();
    <SasInitiator as AmbiguousWhenCloneable<_>>::is_checked_by_compiling();
    <SasAwaitingReveal as AmbiguousWhenCloneable<_>>::is_checked_by_compiling();
}
