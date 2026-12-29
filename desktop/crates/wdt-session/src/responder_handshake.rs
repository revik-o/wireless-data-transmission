use std::sync::Arc;

use tokio::io::{AsyncRead, AsyncWrite};
use wdt_crypto::{CryptoError, DeviceFingerprint, HandshakePrologue, NoiseHandshake, NoiseRole, StaticKeyPair};
use wdt_protocol::{DeviceHello, ErrorCode};

use crate::preamble::PreambleStatus;
use crate::{
    ClosingStranger, ConnectionIntent, ConnectionLimits, EstablishedHandshake, FrameReader, HandshakeChannel,
    HandshakeMessage, HandshakeTimeouts, LocalTrustView, PeerStanding, Preamble, RecordCodec, ResponderTrustCheck,
    SessionError,
};

#[derive(bon::Builder)]
pub struct ResponderHandshake {
    #[cfg(test)]
    static_key_pair: Option<Arc<StaticKeyPair>>,
    local_device_hello: DeviceHello,
    trust_view: Arc<dyn LocalTrustView>,
    #[cfg(test)]
    ephemeral_private_key: Option<Vec<u8>>,
    connection_limits: Arc<ConnectionLimits>,
    #[builder(default)]
    handshake_timeouts: HandshakeTimeouts,
    #[builder(default = true)]
    is_serving: bool,
    #[builder(setters(vis = "pub(crate)"))]
    closing_stranger: Option<ClosingStranger>,
}

impl ResponderHandshake {
    #[cfg(not(test))]
    fn begin_noise(&self, prologue: &[u8]) -> Result<(NoiseHandshake, Arc<StaticKeyPair>), CryptoError> {
        let static_key_pair = self.trust_view.static_key_pair();
        let noise = NoiseHandshake::builder()
            .role(NoiseRole::Responder)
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
                NoiseRole::Responder,
                &static_key_pair,
                prologue,
                ephemeral_private_key,
            ),
            None => NoiseHandshake::builder()
                .role(NoiseRole::Responder)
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
        let revocations = self.trust_view.subscribe_revocations();
        let identity_generation = self.trust_view.identity_generation();
        let mut channel = HandshakeChannel::starting_now(reader, writer, self.handshake_timeouts);
        let initiator_preamble = channel.read_preamble().await?;
        let answer = Preamble::answer(initiator_preamble, !self.is_serving).map_err(SessionError::Handshake)?;
        channel.write_preamble(&answer.bytes).await?;
        match answer.status {
            PreambleStatus::Ok => {}
            PreambleStatus::VersionUnsupported => return Err(SessionError::VersionUnsupported),
            PreambleStatus::Busy => return Err(SessionError::PeerBusy),
        }

        let prologue = HandshakePrologue::compose(&initiator_preamble, &answer.bytes);
        let (mut noise, static_key_pair) = self.begin_noise(&prologue)?;
        noise.read_message(&channel.read_noise_message(HandshakeMessage::One).await?)?;
        channel.write_noise_message(&noise.write_message(&[])?).await?;
        let message_three = channel.read_noise_message(HandshakeMessage::Three).await?;
        let connection_intent = ConnectionIntent::decode(&noise.read_message(&message_three)?)?;

        let remote_public_key = noise
            .remote_static_public_key()
            .ok_or(CryptoError::HandshakeOutOfOrder)?;
        let remote_fingerprint = DeviceFingerprint::of_public_key(&remote_public_key);
        let session = noise.into_session()?;
        let sas_exchange_seed = session.sas_exchange_seed();
        let (mut send_cipher, mut receive_cipher) = session.into_ciphers();

        if remote_fingerprint == static_key_pair.fingerprint() {
            let stranger = self.closing_stranger.as_ref();
            return Self::refuse(&mut channel, &mut send_cipher, ErrorCode::UntrustedPeer, stranger).await;
        }
        if self.trust_view.identity_generation() != identity_generation {
            let stranger = self.closing_stranger_of(self.trust_view.standing_of(&remote_fingerprint));
            return Self::refuse(&mut channel, &mut send_cipher, ErrorCode::UntrustedPeer, stranger).await;
        }
        let revocation_count = self.trust_view.revocation_count(&remote_fingerprint);
        let admitted_standing = self.trust_view.standing_of(&remote_fingerprint);
        let scope = match ResponderTrustCheck::evaluate(
            &*self.trust_view,
            &remote_fingerprint,
            admitted_standing,
            &connection_intent,
        ) {
            Ok(scope) => scope,
            Err(code) => {
                let stranger = self.closing_stranger_of(admitted_standing);
                return Self::refuse(&mut channel, &mut send_cipher, code, stranger).await;
            }
        };
        let admitted_pairing_token = connection_intent
            .pairing_token
            .clone()
            .filter(|token| scope.is_unknown_device() && self.trust_view.is_pairing_token_valid(token));
        let admission_permit = match (&admitted_pairing_token, scope.is_unknown_device()) {
            (_, false) => None,
            (Some(token), true) => Some(self.connection_limits.acquire_token_session(token.clone())),
            (None, true) => Some(self.connection_limits.acquire_unknown_session(remote_fingerprint)),
        };
        let Ok(admission_permit) = admission_permit.transpose() else {
            let stranger = self.closing_stranger.as_ref();
            return Self::refuse(&mut channel, &mut send_cipher, ErrorCode::LimitExceeded, stranger).await;
        };

        channel
            .write_device_hello(&mut send_cipher, &self.local_device_hello)
            .await?;
        let remote_device_hello = channel
            .read_device_hello(&mut receive_cipher, answer.selected_version, false)
            .await?;
        Ok(EstablishedHandshake::builder()
            .role(NoiseRole::Responder)
            .local_fingerprint(static_key_pair.fingerprint())
            .remote_fingerprint(remote_fingerprint)
            .remote_device_hello(remote_device_hello)
            .connection_intent(connection_intent)
            .sas_exchange_seed(sas_exchange_seed)
            .send_cipher(send_cipher)
            .receive_cipher(receive_cipher)
            .scope(scope)
            .admitted_standing(admitted_standing)
            .maybe_admission_permit(admission_permit)
            .maybe_admitted_pairing_token(admitted_pairing_token)
            .identity_generation(identity_generation)
            .revocation_count(revocation_count)
            .revocations(revocations)
            .build())
    }

    async fn refuse<Source: AsyncRead + Unpin, Sink: AsyncWrite + Unpin>(
        channel: &mut HandshakeChannel<'_, Source, Sink>,
        send_cipher: &mut wdt_crypto::TransportCipher,
        code: ErrorCode,
        stranger: Option<&ClosingStranger>,
    ) -> Result<EstablishedHandshake, SessionError> {
        let record = RecordCodec::error_record(code)?;
        if let Some(stranger) = stranger {
            stranger.begin();
        }
        let writing = channel.write_record(send_cipher, &record);
        if let Some(written) = ClosingStranger::unless_evicted(stranger, writing).await {
            written?;
        }
        Err(SessionError::RefusedLocally(code))
    }

    fn closing_stranger_of(&self, standing: PeerStanding) -> Option<&ClosingStranger> {
        self.closing_stranger
            .as_ref()
            .filter(|_| standing == PeerStanding::Unknown)
    }
}
