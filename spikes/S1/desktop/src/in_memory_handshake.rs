use snow::{HandshakeState, TransportState};

use crate::contract::MAXIMUM_NOISE_MESSAGE_BYTES;
use crate::error::SpikeError;
use crate::handshake_role::HandshakeRole;
use crate::noise_handshake::build_fresh_handshake_state;

#[derive(bon::Builder)]
pub struct CompletedHandshake {
    pub initiator_transport: TransportState,
    pub responder_transport: TransportState,
    pub handshake_hash: Vec<u8>,
}

pub fn drive_in_memory_handshake(
    mut initiator: HandshakeState,
    mut responder: HandshakeState,
) -> Result<CompletedHandshake, SpikeError> {
    let mut message = vec![0u8; MAXIMUM_NOISE_MESSAGE_BYTES];
    let mut payload = vec![0u8; MAXIMUM_NOISE_MESSAGE_BYTES];
    while !initiator.is_handshake_finished() {
        let (writer, reader) = if initiator.is_my_turn() {
            (&mut initiator, &mut responder)
        } else {
            (&mut responder, &mut initiator)
        };
        let written = writer.write_message(&[], &mut message)?;
        reader.read_message(&message[..written], &mut payload)?;
    }
    let handshake_hash = initiator.get_handshake_hash().to_vec();
    if handshake_hash != responder.get_handshake_hash() {
        return Err(SpikeError::HandshakeHashMismatch);
    }
    Ok(CompletedHandshake::builder()
        .initiator_transport(initiator.into_transport_mode()?)
        .responder_transport(responder.into_transport_mode()?)
        .handshake_hash(handshake_hash)
        .build())
}

pub fn complete_fresh_in_memory_handshake() -> Result<CompletedHandshake, SpikeError> {
    drive_in_memory_handshake(
        build_fresh_handshake_state(HandshakeRole::Initiator)?,
        build_fresh_handshake_state(HandshakeRole::Responder)?,
    )
}
