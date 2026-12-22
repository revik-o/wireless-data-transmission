use std::io;
use std::ops::RangeInclusive;

use tokio::io::{AsyncRead, AsyncReadExt};

use crate::{HandshakeFailureKind, SessionError};

const HEADER_LENGTH: usize = 2;

#[derive(Debug)]
pub enum FrameFailure {
    LengthRejected,
    Io(io::Error),
}

impl FrameFailure {
    pub fn into_handshake_error(self) -> SessionError {
        match self {
            Self::LengthRejected => SessionError::Handshake(HandshakeFailureKind::HandshakeMessageLength),
            Self::Io(error) => SessionError::Io(error),
        }
    }

    pub fn into_transport_error(self) -> SessionError {
        match self {
            Self::LengthRejected => SessionError::ProtocolViolation,
            Self::Io(error) => SessionError::Io(error),
        }
    }
}

pub struct FrameReader<Source> {
    source: Source,
    header: [u8; HEADER_LENGTH],
    header_filled: usize,
    body: Vec<u8>,
    body_filled: usize,
    body_length: Option<usize>,
}

impl<Source: AsyncRead + Unpin> FrameReader<Source> {
    pub fn new(source: Source) -> Self {
        Self {
            source,
            header: [0; HEADER_LENGTH],
            header_filled: 0,
            body: Vec::new(),
            body_filled: 0,
            body_length: None,
        }
    }

    pub fn source_mut(&mut self) -> &mut Source {
        &mut self.source
    }

    pub async fn next_frame(&mut self, allowed_lengths: &RangeInclusive<usize>) -> Result<Vec<u8>, FrameFailure> {
        let body_length = match self.body_length {
            Some(body_length) => body_length,
            None => self.read_header(allowed_lengths).await?,
        };
        while self.body_filled < body_length {
            let received = self
                .source
                .read(&mut self.body[self.body_filled..])
                .await
                .map_err(FrameFailure::Io)?;
            if received == 0 {
                return Err(FrameFailure::Io(io::ErrorKind::UnexpectedEof.into()));
            }
            self.body_filled += received;
        }
        self.body_length = None;
        self.body_filled = 0;
        Ok(std::mem::take(&mut self.body))
    }

    async fn read_header(&mut self, allowed_lengths: &RangeInclusive<usize>) -> Result<usize, FrameFailure> {
        while self.header_filled < HEADER_LENGTH {
            let received = self
                .source
                .read(&mut self.header[self.header_filled..])
                .await
                .map_err(FrameFailure::Io)?;
            if received == 0 {
                return Err(FrameFailure::Io(io::ErrorKind::UnexpectedEof.into()));
            }
            self.header_filled += received;
        }
        self.header_filled = 0;
        let body_length = usize::from(u16::from_be_bytes(self.header));
        if !allowed_lengths.contains(&body_length) {
            return Err(FrameFailure::LengthRejected);
        }
        self.body = vec![0; body_length];
        self.body_length = Some(body_length);
        Ok(body_length)
    }
}

#[cfg(test)]
mod tests {
    use tokio::io::{AsyncReadExt, AsyncWriteExt, duplex};

    use super::{FrameFailure, FrameReader};

    #[tokio::test]
    async fn reads_a_frame_that_arrives_in_pieces() {
        let (mut writer, reader) = duplex(64);
        let mut frames = FrameReader::new(reader);
        tokio::spawn(async move {
            for piece in [&[0_u8][..], &[3, 7], &[8], &[9]] {
                writer.write_all(piece).await.unwrap();
                tokio::task::yield_now().await;
            }
        });

        assert_eq!(frames.next_frame(&(1..=5)).await.unwrap(), vec![7, 8, 9]);
    }

    #[tokio::test]
    async fn rejects_a_length_from_the_header_and_leaves_the_body_unread() {
        let (mut writer, reader) = duplex(64);
        let mut frames = FrameReader::new(reader);
        writer.write_all(&[0, 4, 1, 2, 3, 4]).await.unwrap();

        let outcome = frames.next_frame(&(1..=3)).await;

        assert!(matches!(outcome, Err(FrameFailure::LengthRejected)));
        let mut unread = [0_u8; 4];
        frames.source_mut().read_exact(&mut unread).await.unwrap();
        assert_eq!(unread, [1, 2, 3, 4]);
    }

    #[tokio::test]
    async fn an_end_of_stream_inside_a_frame_is_an_unexpected_eof() {
        let (mut writer, reader) = duplex(64);
        let mut frames = FrameReader::new(reader);
        writer.write_all(&[0, 4, 1]).await.unwrap();
        drop(writer);

        match frames.next_frame(&(1..=9)).await {
            Err(FrameFailure::Io(error)) => assert_eq!(error.kind(), std::io::ErrorKind::UnexpectedEof),
            other => panic!("unexpected {other:?}"),
        }
    }
}
