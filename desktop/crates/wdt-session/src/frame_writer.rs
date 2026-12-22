use tokio::io::{AsyncWrite, AsyncWriteExt};
use tokio::time::timeout;
use wdt_protocol::ProtocolTimeouts;

use crate::SessionError;

pub struct FrameWriter;

impl FrameWriter {
    pub fn framed(payload: &[u8]) -> Result<Vec<u8>, SessionError> {
        let payload_length = u16::try_from(payload.len()).map_err(|_| SessionError::ProtocolViolation)?;
        let mut frame = Vec::with_capacity(2 + payload.len());
        frame.extend_from_slice(&payload_length.to_be_bytes());
        frame.extend_from_slice(payload);
        Ok(frame)
    }

    pub async fn write_frame<Sink: AsyncWrite + Unpin>(sink: &mut Sink, payload: &[u8]) -> Result<(), SessionError> {
        Self::write_all(sink, &Self::framed(payload)?).await
    }

    pub async fn write_all<Sink: AsyncWrite + Unpin>(sink: &mut Sink, bytes: &[u8]) -> Result<(), SessionError> {
        timeout(ProtocolTimeouts::WRITE_STALL, async {
            sink.write_all(bytes).await?;
            sink.flush().await
        })
        .await
        .map_err(|_| SessionError::WriteStall)??;
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use tokio::io::{AsyncReadExt, duplex};

    use super::FrameWriter;
    use crate::SessionError;

    #[tokio::test]
    async fn writes_the_big_endian_length_then_the_payload() {
        let (mut sink, mut source) = duplex(64);

        FrameWriter::write_frame(&mut sink, &[9, 8, 7]).await.unwrap();

        let mut written = [0_u8; 5];
        source.read_exact(&mut written).await.unwrap();
        assert_eq!(written, [0, 3, 9, 8, 7]);
    }

    #[tokio::test(start_paused = true)]
    async fn a_write_that_blocks_for_sixty_seconds_is_a_write_stall() {
        let (mut sink, _source) = duplex(4);

        let outcome = FrameWriter::write_frame(&mut sink, &[0; 64]).await;

        assert!(matches!(outcome, Err(SessionError::WriteStall)));
    }

    #[tokio::test]
    async fn refuses_a_payload_that_does_not_fit_the_length_field() {
        let (mut sink, _source) = duplex(64);

        let outcome = FrameWriter::write_frame(&mut sink, &vec![0; 65_536]).await;

        assert!(matches!(outcome, Err(SessionError::ProtocolViolation)));
    }
}
