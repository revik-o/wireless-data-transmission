use std::ops::RangeInclusive;

use tokio::io::{AsyncRead, AsyncReadExt, AsyncWrite};
use wdt_crypto::TransportCipher;
use wdt_protocol::{ControlMessage, DeviceHello, ProtocolLimits, Record};

use crate::preamble::PREAMBLE_LENGTH;
use crate::{FrameFailure, FrameReader, FrameWriter, HandshakeDeadlines, RecordCodec, SessionError};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum HandshakeMessage {
    One,
    Two,
    Three,
}

impl HandshakeMessage {
    pub fn allowed_frame_lengths(self) -> RangeInclusive<usize> {
        match self {
            Self::One => 32..=32,
            Self::Two => 96..=96,
            Self::Three => 65..=320,
        }
    }
}

pub struct HandshakeChannel<'connection, Source, Sink> {
    reader: &'connection mut FrameReader<Source>,
    writer: &'connection mut Sink,
    deadlines: HandshakeDeadlines,
}

impl<'connection, Source: AsyncRead + Unpin, Sink: AsyncWrite + Unpin> HandshakeChannel<'connection, Source, Sink> {
    pub fn starting_now(reader: &'connection mut FrameReader<Source>, writer: &'connection mut Sink) -> Self {
        Self {
            reader,
            writer,
            deadlines: HandshakeDeadlines::starting_now(),
        }
    }

    pub async fn read_preamble(&mut self) -> Result<[u8; PREAMBLE_LENGTH], SessionError> {
        let deadline = self.deadlines.next_frame_deadline();
        let source = self.reader.source_mut();
        HandshakeDeadlines::within(deadline, async {
            let mut preamble = [0_u8; PREAMBLE_LENGTH];
            source.read_exact(&mut preamble).await?;
            Ok(preamble)
        })
        .await
    }

    async fn write_within_phase(&mut self, bytes: &[u8]) -> Result<(), SessionError> {
        let deadline = self.deadlines.phase_deadline();
        HandshakeDeadlines::within(deadline, FrameWriter::write_all(&mut *self.writer, bytes)).await
    }

    pub async fn write_preamble(&mut self, preamble: &[u8; PREAMBLE_LENGTH]) -> Result<(), SessionError> {
        self.write_within_phase(preamble).await
    }

    pub async fn read_noise_message(&mut self, message: HandshakeMessage) -> Result<Vec<u8>, SessionError> {
        let deadline = self.deadlines.next_frame_deadline();
        let allowed_lengths = message.allowed_frame_lengths();
        let reader = &mut *self.reader;
        HandshakeDeadlines::within(deadline, async {
            reader
                .next_frame(&allowed_lengths)
                .await
                .map_err(FrameFailure::into_handshake_error)
        })
        .await
    }

    pub async fn write_noise_message(&mut self, message: &[u8]) -> Result<(), SessionError> {
        self.write_within_phase(&FrameWriter::framed(message)?).await
    }

    pub async fn write_record(&mut self, cipher: &mut TransportCipher, record: &Record) -> Result<(), SessionError> {
        let frame = RecordCodec::seal(cipher, record)?;
        self.write_within_phase(&FrameWriter::framed(&frame)?).await
    }

    pub async fn write_device_hello(
        &mut self,
        cipher: &mut TransportCipher,
        device_hello: &DeviceHello,
    ) -> Result<(), SessionError> {
        let record = RecordCodec::control_record(&ControlMessage::DeviceHello(device_hello.clone()))?;
        self.write_record(cipher, &record).await
    }

    pub async fn read_device_hello(
        &mut self,
        cipher: &mut TransportCipher,
        selected_version: u8,
        accepts_error_from_responder: bool,
    ) -> Result<DeviceHello, SessionError> {
        let allowed_lengths =
            ProtocolLimits::MINIMUM_TRANSPORT_FRAME_BYTES..=ProtocolLimits::MAXIMUM_TRANSPORT_FRAME_BYTES;
        let reader = &mut *self.reader;
        let frame = HandshakeDeadlines::within(self.deadlines.phase_deadline(), async {
            reader
                .next_frame(&allowed_lengths)
                .await
                .map_err(FrameFailure::into_transport_error)
        })
        .await?;
        let Record::ControlMessage { body } = RecordCodec::open(cipher, &frame)? else {
            return Err(SessionError::ProtocolViolation);
        };
        if body.len() > ProtocolLimits::MAXIMUM_DEVICE_HELLO_BYTES {
            return Err(SessionError::ProtocolViolation);
        }
        match ControlMessage::decode(&body) {
            Ok(ControlMessage::DeviceHello(device_hello))
                if device_hello.protocol_version.get() == u64::from(selected_version) =>
            {
                Ok(device_hello)
            }
            Ok(ControlMessage::Error(error)) if accepts_error_from_responder => {
                Err(SessionError::RefusedByPeer(error.code))
            }
            _ => Err(SessionError::ProtocolViolation),
        }
    }
}

#[cfg(test)]
mod tests {
    use tokio::io::duplex;
    use tokio::time::Instant;

    use super::HandshakeChannel;
    use crate::{FrameReader, HandshakeFailureKind, SessionError};

    #[tokio::test(start_paused = true)]
    async fn a_write_that_the_peer_never_reads_fails_at_the_ten_second_phase_deadline() {
        let (stream, _peer) = duplex(4);
        let (source, mut sink) = tokio::io::split(stream);
        let mut reader = FrameReader::new(source);
        let mut channel = HandshakeChannel::starting_now(&mut reader, &mut sink);
        let started = Instant::now();

        let outcome = channel.write_preamble(b"WDT2\x01\0\0\0").await;

        assert!(matches!(
            outcome,
            Err(SessionError::Handshake(HandshakeFailureKind::HandshakeDeadline))
        ));
        assert_eq!(started.elapsed().as_secs(), 10);
    }
}
