use std::sync::Arc;

use tokio::io::{AsyncRead, AsyncWrite};
use wdt_crypto::{CryptoError, DeviceFingerprint, HandshakePrologue, NoiseHandshake, NoiseRole, StaticKeyPair};
use wdt_protocol::{DeviceHello, ErrorCode};

use crate::{
    ConnectionIntent, ConnectionPurpose, EstablishedHandshake, FrameReader, HandshakeChannel, HandshakeFailureKind,
    HandshakeMessage, HandshakeTimeouts, LocalTrustView, PeerStanding, Preamble, SessionError, SessionScope,
    TrustObservation,
};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ExpectedPeer {
    Fingerprint(DeviceFingerprint),
    Unverified,
}

#[derive(bon::Builder)]
pub struct InitiatorHandshake {
    #[cfg(test)]
    static_key_pair: Option<Arc<StaticKeyPair>>,
    expected_peer: ExpectedPeer,
    connection_intent: ConnectionIntent,
    local_device_hello: DeviceHello,
    trust_view: Arc<dyn LocalTrustView>,
    trust_observation: TrustObservation,
    #[builder(default)]
    handshake_timeouts: HandshakeTimeouts,
    #[cfg(test)]
    ephemeral_private_key: Option<Vec<u8>>,
}

impl InitiatorHandshake {
    #[cfg(not(test))]
    fn begin_noise(&self, prologue: &[u8]) -> Result<(NoiseHandshake, Arc<StaticKeyPair>), CryptoError> {
        let static_key_pair = self.trust_view.static_key_pair();
        let noise = NoiseHandshake::builder()
            .role(NoiseRole::Initiator)
            .static_key_pair(&static_key_pair)
            .prologue(prologue)
            .build()?;
        Ok((noise, static_key_pair))
    }

    #[cfg(test)]
    fn begin_noise(&self, prologue: &[u8]) -> Result<(NoiseHandshake, Arc<StaticKeyPair>), CryptoError> {
        let static_key_pair = self
            .static_key_pair
            .clone()
            .unwrap_or_else(|| self.trust_view.static_key_pair());
        let noise = match &self.ephemeral_private_key {
            Some(ephemeral_private_key) => NoiseHandshake::with_fixed_ephemeral_key(
                NoiseRole::Initiator,
                &static_key_pair,
                prologue,
                ephemeral_private_key,
            ),
            None => NoiseHandshake::builder()
                .role(NoiseRole::Initiator)
                .static_key_pair(&static_key_pair)
                .prologue(prologue)
                .build(),
        }?;
        Ok((noise, static_key_pair))
    }

    pub async fn run<Source, Sink>(
        self,
        reader: &mut FrameReader<Source>,
        writer: &mut Sink,
    ) -> Result<EstablishedHandshake, SessionError>
    where
        Source: AsyncRead + Unpin,
        Sink: AsyncWrite + Unpin,
    {
        let may_only_pair = self.expected_peer == ExpectedPeer::Unverified
            && self.connection_intent.connection_purpose != ConnectionPurpose::Control;
        if may_only_pair {
            return Err(SessionError::UnverifiedPeerMayOnlyPair);
        }
        let mut channel = HandshakeChannel::starting_now(reader, writer, self.handshake_timeouts);
        let initiator_preamble = Preamble::initiator_bytes();
        channel.write_preamble(&initiator_preamble).await?;
        let responder_preamble = channel.read_preamble().await?;
        let selected_version = Preamble::read_answer(responder_preamble, Preamble::HIGHEST_VERSION)?;

        let prologue = HandshakePrologue::compose(&initiator_preamble, &responder_preamble);
        let (mut noise, static_key_pair) = self.begin_noise(&prologue)?;
        channel.write_noise_message(&noise.write_message(&[])?).await?;
        let message_two = channel.read_noise_message(HandshakeMessage::Two).await?;
        noise.read_message(&message_two)?;

        let remote_public_key = noise
            .remote_static_public_key()
            .ok_or(CryptoError::HandshakeOutOfOrder)?;
        let remote_fingerprint = DeviceFingerprint::of_public_key(&remote_public_key);
        if remote_fingerprint == static_key_pair.fingerprint() {
            return Err(SessionError::Handshake(HandshakeFailureKind::RemoteKeyMismatch));
        }
        let revocation_count = self
            .trust_observation
            .revocation_count_of(&*self.trust_view, &remote_fingerprint);
        let admitted_standing = self.trust_view.standing_of(&remote_fingerprint);
        if let ExpectedPeer::Fingerprint(expected) = self.expected_peer
            && expected != remote_fingerprint
        {
            return Err(SessionError::Handshake(HandshakeFailureKind::RemoteKeyMismatch));
        }

        let identity_generation = self.trust_observation.identity_generation;
        let is_presence_to_an_unpaired_peer = self.connection_intent.connection_purpose == ConnectionPurpose::Presence
            && admitted_standing != PeerStanding::TrustedByPairing;
        if is_presence_to_an_unpaired_peer
            || self.trust_view.identity_generation() != identity_generation
            || self.trust_view.revocation_count(&remote_fingerprint) != revocation_count
        {
            return Err(SessionError::RefusedLocally(ErrorCode::UntrustedPeer));
        }
        let message_three = noise.write_message(&self.connection_intent.encode()?)?;
        channel.write_noise_message(&message_three).await?;
        let session = noise.into_session()?;
        let sas_exchange_seed = session.sas_exchange_seed();
        let (mut send_cipher, mut receive_cipher) = session.into_ciphers();

        channel
            .write_device_hello(&mut send_cipher, &self.local_device_hello)
            .await?;
        let remote_device_hello = channel
            .read_device_hello(&mut receive_cipher, selected_version, true)
            .await?;
        Ok(EstablishedHandshake::builder()
            .role(NoiseRole::Initiator)
            .local_fingerprint(static_key_pair.fingerprint())
            .remote_fingerprint(remote_fingerprint)
            .remote_device_hello(remote_device_hello)
            .connection_intent(self.connection_intent)
            .sas_exchange_seed(sas_exchange_seed)
            .send_cipher(send_cipher)
            .receive_cipher(receive_cipher)
            .scope(SessionScope::FullTrust)
            .admitted_standing(admitted_standing)
            .identity_generation(identity_generation)
            .revocation_count(revocation_count)
            .revocations(self.trust_observation.revocations)
            .build())
    }
}
