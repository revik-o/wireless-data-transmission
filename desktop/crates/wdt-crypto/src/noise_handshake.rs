use std::ops::RangeInclusive;
use std::sync::Arc;

use snow::{Builder, HandshakeState};
use zeroize::Zeroizing;

use crate::checked_crypto_resolver::CheckedCryptoResolver;
use crate::diffie_hellman_audit::DiffieHellmanAudit;
use crate::noise_handshake_parameters::KEY_LENGTH;
use crate::{CryptoError, NoiseHandshakeParameters, NoiseRole, NoiseSession, StaticKeyPair, TransportCipher};

const MESSAGE_BUFFER_LENGTH: usize = 65_535;
const MESSAGE_LENGTHS: [RangeInclusive<usize>; 3] = [32..=32, 96..=96, 65..=320];
const PAYLOAD_LENGTHS: [RangeInclusive<usize>; 3] = [0..=0, 0..=0, 1..=256];

pub struct NoiseHandshake {
    role: NoiseRole,
    state: Option<HandshakeState>,
    completed_message_count: usize,
    audit: Arc<DiffieHellmanAudit>,
}

#[bon::bon]
impl NoiseHandshake {
    #[builder]
    pub fn new(role: NoiseRole, static_key_pair: &StaticKeyPair, prologue: &[u8]) -> Result<Self, CryptoError> {
        let audit = Arc::new(DiffieHellmanAudit::default());
        let builder = Self::configured_builder(&audit, static_key_pair, prologue)?;
        Self::from_builder(role, builder, audit)
    }
}

impl NoiseHandshake {
    pub(crate) fn configured_builder<'key>(
        audit: &Arc<DiffieHellmanAudit>,
        static_key_pair: &'key StaticKeyPair,
        prologue: &'key [u8],
    ) -> Result<Builder<'key>, CryptoError> {
        let resolver = CheckedCryptoResolver::reporting_to(Arc::clone(audit));
        Ok(
            Builder::with_resolver(NoiseHandshakeParameters::parse()?, Box::new(resolver))
                .local_private_key(static_key_pair.private_key_bytes())?
                .prologue(prologue)?,
        )
    }

    fn from_builder(
        role: NoiseRole,
        builder: Builder<'_>,
        audit: Arc<DiffieHellmanAudit>,
    ) -> Result<Self, CryptoError> {
        let state = match role {
            NoiseRole::Initiator => builder.build_initiator()?,
            NoiseRole::Responder => builder.build_responder()?,
        };
        Ok(Self {
            role,
            state: Some(state),
            completed_message_count: 0,
            audit,
        })
    }

    pub fn write_message(&mut self, payload: &[u8]) -> Result<Vec<u8>, CryptoError> {
        let message_index = self.completed_message_count;
        let outcome = self.write_checked(message_index, payload);
        self.finish_step(outcome)
    }

    pub fn read_message(&mut self, message: &[u8]) -> Result<Vec<u8>, CryptoError> {
        let message_index = self.completed_message_count;
        let outcome = self.read_checked(message_index, message);
        self.finish_step(outcome)
    }

    pub fn remote_static_public_key(&self) -> Option<[u8; KEY_LENGTH]> {
        self.state.as_ref()?.get_remote_static()?.try_into().ok()
    }

    pub fn is_finished(&self) -> bool {
        self.state.as_ref().is_some_and(HandshakeState::is_handshake_finished)
    }

    #[allow(clippy::disallowed_methods)]
    pub fn into_session(mut self) -> Result<NoiseSession, CryptoError> {
        let mut state = self.state.take().ok_or(CryptoError::HandshakeOutOfOrder)?;
        if !state.is_handshake_finished() {
            return Err(CryptoError::HandshakeOutOfOrder);
        }
        let handshake_hash: [u8; KEY_LENGTH] = state
            .get_handshake_hash()
            .try_into()
            .map_err(|_| CryptoError::HandshakeOutOfOrder)?;
        let remote_static_public_key: [u8; KEY_LENGTH] = state
            .get_remote_static()
            .and_then(|key| key.try_into().ok())
            .ok_or(CryptoError::HandshakeOutOfOrder)?;
        let split_keys = Zeroizing::new(state.dangerously_get_raw_split());
        drop(state);
        let (initiator_to_responder_key, responder_to_initiator_key) = &*split_keys;
        let (send_key, receive_key) = match self.role {
            NoiseRole::Initiator => (initiator_to_responder_key, responder_to_initiator_key),
            NoiseRole::Responder => (responder_to_initiator_key, initiator_to_responder_key),
        };
        Ok(NoiseSession::builder()
            .role(self.role)
            .handshake_hash(handshake_hash)
            .remote_static_public_key(remote_static_public_key)
            .send_cipher(TransportCipher::from_key(send_key)?)
            .receive_cipher(TransportCipher::from_key(receive_key)?)
            .build())
    }

    fn write_checked(&mut self, message_index: usize, payload: &[u8]) -> Result<Vec<u8>, CryptoError> {
        self.ensure_active()?;
        let allowed_lengths = PAYLOAD_LENGTHS
            .get(message_index)
            .ok_or(CryptoError::HandshakeOutOfOrder)?;
        if !allowed_lengths.contains(&payload.len()) {
            return Err(CryptoError::HandshakeMessageLength);
        }
        let state = self.state.as_mut().ok_or(CryptoError::HandshakeOutOfOrder)?;
        let mut message = vec![0_u8; MESSAGE_BUFFER_LENGTH];
        let written = state
            .write_message(payload, &mut message)
            .map_err(|snow_error| self.translate(snow_error))?;
        message.truncate(written);
        Ok(message)
    }

    fn read_checked(&mut self, message_index: usize, message: &[u8]) -> Result<Vec<u8>, CryptoError> {
        self.ensure_active()?;
        let allowed_lengths = MESSAGE_LENGTHS
            .get(message_index)
            .ok_or(CryptoError::HandshakeOutOfOrder)?;
        if !allowed_lengths.contains(&message.len()) {
            return Err(CryptoError::HandshakeMessageLength);
        }
        let state = self.state.as_mut().ok_or(CryptoError::HandshakeOutOfOrder)?;
        let mut payload = vec![0_u8; MESSAGE_BUFFER_LENGTH];
        let written = state
            .read_message(message, &mut payload)
            .map_err(|snow_error| self.translate(snow_error))?;
        payload.truncate(written);
        Ok(payload)
    }

    fn ensure_active(&self) -> Result<(), CryptoError> {
        if self.state.is_none() {
            return Err(CryptoError::HandshakeOutOfOrder);
        }
        Ok(())
    }

    fn finish_step(&mut self, outcome: Result<Vec<u8>, CryptoError>) -> Result<Vec<u8>, CryptoError> {
        match outcome {
            Ok(bytes) => {
                self.completed_message_count += 1;
                Ok(bytes)
            }
            Err(error) => {
                self.state = None;
                Err(error)
            }
        }
    }

    fn translate(&self, snow_error: snow::Error) -> CryptoError {
        match (snow_error, self.audit.failure()) {
            (snow::Error::Dh, Some(failure)) => failure.kind.into(),
            (snow::Error::Decrypt, _) => CryptoError::HandshakeDecryptionFailed,
            (other, _) => CryptoError::Noise(other),
        }
    }

    #[cfg(test)]
    pub(crate) fn audit(&self) -> &DiffieHellmanAudit {
        &self.audit
    }
}

#[cfg(any(test, feature = "test-support"))]
impl NoiseHandshake {
    #[allow(clippy::disallowed_methods)]
    pub fn with_fixed_ephemeral_key(
        role: NoiseRole,
        static_key_pair: &StaticKeyPair,
        prologue: &[u8],
        ephemeral_private_key: &[u8],
    ) -> Result<Self, CryptoError> {
        let audit = Arc::new(DiffieHellmanAudit::default());
        let builder = Self::configured_builder(&audit, static_key_pair, prologue)?
            .fixed_ephemeral_key_for_testing_only(ephemeral_private_key);
        Self::from_builder(role, builder, audit)
    }
}

#[cfg(test)]
mod tests {
    use super::NoiseHandshake;
    use crate::{CryptoError, HandshakePrologue, NoiseRole, SasExchangeStart, StaticKeyPair};

    fn generated_pair() -> (NoiseHandshake, NoiseHandshake) {
        let prologue = HandshakePrologue::compose(&[1; 8], &[2; 8]);
        let initiator_keys = StaticKeyPair::generate().unwrap();
        let responder_keys = StaticKeyPair::generate().unwrap();
        let build = |role, keys: &StaticKeyPair| {
            NoiseHandshake::builder()
                .role(role)
                .static_key_pair(keys)
                .prologue(&prologue)
                .build()
                .unwrap()
        };
        (
            build(NoiseRole::Initiator, &initiator_keys),
            build(NoiseRole::Responder, &responder_keys),
        )
    }

    fn complete(initiator: &mut NoiseHandshake, responder: &mut NoiseHandshake) {
        let message_one = initiator.write_message(&[]).unwrap();
        responder.read_message(&message_one).unwrap();
        let message_two = responder.write_message(&[]).unwrap();
        initiator.read_message(&message_two).unwrap();
        let message_three = initiator.write_message(b"{\"connectionPurpose\":\"control\"}").unwrap();
        responder.read_message(&message_three).unwrap();
    }

    #[test]
    fn generated_keys_complete_a_handshake_and_agree_on_the_code() {
        let (mut initiator, mut responder) = generated_pair();

        complete(&mut initiator, &mut responder);

        let initiator_session = initiator.into_session().unwrap();
        let responder_session = responder.into_session().unwrap();
        let SasExchangeStart::Responder { exchange, commitment } =
            responder_session.sas_exchange_seed().start().unwrap()
        else {
            panic!("the responder side does not commit");
        };
        let SasExchangeStart::Initiator(initiator_exchange) = initiator_session.sas_exchange_seed().start().unwrap()
        else {
            panic!("the initiator side committed");
        };
        let awaiting_reveal = initiator_exchange.accept_commitment(commitment).unwrap();
        let opening = exchange.reveal(awaiting_reveal.initiator_nonce()).unwrap();
        assert!(awaiting_reveal.check_reveal(&opening.responder_nonce).unwrap() == opening.code);
    }

    #[test]
    fn refuses_a_payload_in_message_one_and_in_message_two() {
        let (mut initiator, mut responder) = generated_pair();
        assert!(matches!(
            initiator.write_message(b"x"),
            Err(CryptoError::HandshakeMessageLength)
        ));

        let (mut initiator, mut responder_again) = generated_pair();
        let message_one = initiator.write_message(&[]).unwrap();
        responder_again.read_message(&message_one).unwrap();
        assert!(matches!(
            responder_again.write_message(b"x"),
            Err(CryptoError::HandshakeMessageLength)
        ));
        assert!(responder.write_message(&[]).is_err());
    }

    #[test]
    fn refuses_a_message_three_payload_of_zero_or_257_bytes() {
        for payload in [vec![], vec![b'a'; 257]] {
            let (mut initiator, mut responder) = generated_pair();
            let message_one = initiator.write_message(&[]).unwrap();
            responder.read_message(&message_one).unwrap();
            let message_two = responder.write_message(&[]).unwrap();
            initiator.read_message(&message_two).unwrap();

            assert!(matches!(
                initiator.write_message(&payload),
                Err(CryptoError::HandshakeMessageLength)
            ));
        }
    }

    #[test]
    fn refuses_messages_of_the_wrong_length_before_reading_them() {
        let (_, mut responder) = generated_pair();

        assert!(matches!(
            responder.read_message(&[0; 33]),
            Err(CryptoError::HandshakeMessageLength)
        ));
    }

    #[test]
    fn a_tampered_message_three_fails_and_the_handshake_cannot_continue() {
        let (mut initiator, mut responder) = generated_pair();
        let message_one = initiator.write_message(&[]).unwrap();
        responder.read_message(&message_one).unwrap();
        let message_two = responder.write_message(&[]).unwrap();
        initiator.read_message(&message_two).unwrap();
        let mut message_three = initiator.write_message(b"{\"connectionPurpose\":\"control\"}").unwrap();
        let last = message_three.len() - 1;
        message_three[last] ^= 1;

        assert!(matches!(
            responder.read_message(&message_three),
            Err(CryptoError::HandshakeDecryptionFailed)
        ));
        assert!(matches!(
            responder.read_message(&message_three),
            Err(CryptoError::HandshakeOutOfOrder)
        ));
        assert!(!responder.is_finished());
        assert!(responder.into_session().is_err());
    }

    #[test]
    fn a_session_cannot_be_taken_before_the_handshake_finishes() {
        let (mut initiator, _) = generated_pair();
        initiator.write_message(&[]).unwrap();

        assert!(matches!(
            initiator.into_session(),
            Err(CryptoError::HandshakeOutOfOrder)
        ));
    }

    #[test]
    fn a_fourth_message_is_refused() {
        let (mut initiator, mut responder) = generated_pair();
        complete(&mut initiator, &mut responder);

        assert!(matches!(
            initiator.write_message(&[]),
            Err(CryptoError::HandshakeOutOfOrder)
        ));
    }
}
