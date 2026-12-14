use std::io::{Read, Write};

use snow::{Builder, HandshakeState};

use crate::contract::{MAXIMUM_NOISE_MESSAGE_BYTES, NOISE_PROTOCOL_NAME, PROLOGUE};
use crate::error::SpikeError;
use crate::frame_codec::{frame_writer, read_frame, write_frame};
use crate::handshake_role::HandshakeRole;
use crate::secure_channel::SecureChannel;

pub fn generate_static_private_key() -> Result<Vec<u8>, SpikeError> {
    let key_pair = Builder::new(NOISE_PROTOCOL_NAME.parse()?).generate_keypair()?;
    Ok(key_pair.private)
}

pub fn configured_builder(static_private_key: &[u8]) -> Result<Builder<'_>, SpikeError> {
    let builder = Builder::new(NOISE_PROTOCOL_NAME.parse()?)
        .prologue(PROLOGUE)?
        .local_private_key(static_private_key)?;
    Ok(builder)
}

pub fn build_handshake_state(
    role: HandshakeRole,
    static_private_key: &[u8],
) -> Result<HandshakeState, SpikeError> {
    let builder = configured_builder(static_private_key)?;
    let handshake_state = match role {
        HandshakeRole::Initiator => builder.build_initiator()?,
        HandshakeRole::Responder => builder.build_responder()?,
    };
    Ok(handshake_state)
}

pub fn build_fresh_handshake_state(role: HandshakeRole) -> Result<HandshakeState, SpikeError> {
    build_handshake_state(role, &generate_static_private_key()?)
}

pub fn perform_handshake<Stream: Read + Write>(
    stream: Stream,
    mut handshake_state: HandshakeState,
) -> Result<SecureChannel<Stream>, SpikeError> {
    let mut stream = frame_writer(stream);
    let mut outgoing = vec![0u8; MAXIMUM_NOISE_MESSAGE_BYTES];
    let mut incoming = Vec::new();
    let mut received_payload = vec![0u8; MAXIMUM_NOISE_MESSAGE_BYTES];
    while !handshake_state.is_handshake_finished() {
        if handshake_state.is_my_turn() {
            let written = handshake_state.write_message(&[], &mut outgoing)?;
            write_frame(&mut stream, &outgoing[..written])?;
        } else {
            read_frame(stream.get_mut(), &mut incoming)?;
            let payload_length = handshake_state.read_message(&incoming, &mut received_payload)?;
            if payload_length != 0 {
                return Err(SpikeError::UnexpectedHandshakePayload {
                    length: payload_length,
                });
            }
        }
    }
    let handshake_hash = handshake_state.get_handshake_hash().to_vec();
    let transport_state = handshake_state.into_transport_mode()?;
    Ok(SecureChannel::new(stream, transport_state, handshake_hash))
}
