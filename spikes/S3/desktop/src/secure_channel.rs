use std::io::{BufWriter, Read, Write};

use snow::TransportState;

use crate::contract::MAXIMUM_NOISE_MESSAGE_BYTES;
use crate::error::SpikeError;
use crate::frame_codec::{read_frame, write_frame};

pub struct SecureChannel<Stream: Write> {
    stream: BufWriter<Stream>,
    transport_state: TransportState,
    handshake_hash: Vec<u8>,
    outgoing_ciphertext: Vec<u8>,
    incoming_ciphertext: Vec<u8>,
    incoming_plaintext: Vec<u8>,
}

impl<Stream: Read + Write> SecureChannel<Stream> {
    pub fn new(
        stream: BufWriter<Stream>,
        transport_state: TransportState,
        handshake_hash: Vec<u8>,
    ) -> Self {
        Self {
            stream,
            transport_state,
            handshake_hash,
            outgoing_ciphertext: vec![0u8; MAXIMUM_NOISE_MESSAGE_BYTES],
            incoming_ciphertext: Vec::new(),
            incoming_plaintext: vec![0u8; MAXIMUM_NOISE_MESSAGE_BYTES],
        }
    }

    pub fn handshake_hash(&self) -> &[u8] {
        &self.handshake_hash
    }

    pub fn send(&mut self, plaintext: &[u8]) -> Result<(), SpikeError> {
        let written = self
            .transport_state
            .write_message(plaintext, &mut self.outgoing_ciphertext)?;
        write_frame(&mut self.stream, &self.outgoing_ciphertext[..written])
    }

    pub fn receive(&mut self) -> Result<&[u8], SpikeError> {
        read_frame(self.stream.get_mut(), &mut self.incoming_ciphertext)?;
        let read = self
            .transport_state
            .read_message(&self.incoming_ciphertext, &mut self.incoming_plaintext)?;
        Ok(&self.incoming_plaintext[..read])
    }
}
