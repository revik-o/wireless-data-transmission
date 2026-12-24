use std::fmt::{self, Debug, Formatter};

use crate::{ChunkEnd, DataSegment, ProtocolError, ProtocolLimits, SessionKind};

const CONTROL_MESSAGE_TYPE: u8 = 0x01;
const DATA_SEGMENT_TYPE: u8 = 0x02;
const CHUNK_END_TYPE: u8 = 0x03;
const PING_TYPE: u8 = 0x04;
const PONG_TYPE: u8 = 0x05;
const DATA_SEGMENT_HEADER_BYTES: usize = 12;

#[derive(Clone, PartialEq, Eq)]
pub enum Record {
    ControlMessage { body: Vec<u8> },
    DataSegment(DataSegment),
    ChunkEnd(ChunkEnd),
    Ping,
    Pong,
}

impl Debug for Record {
    fn fmt(&self, formatter: &mut Formatter<'_>) -> fmt::Result {
        match self {
            Self::ControlMessage { body } => formatter
                .debug_struct("ControlMessage")
                .field("length", &body.len())
                .finish_non_exhaustive(),
            Self::DataSegment(segment) => Debug::fmt(segment, formatter),
            Self::ChunkEnd(chunk_end) => Debug::fmt(chunk_end, formatter),
            Self::Ping => formatter.write_str("Ping"),
            Self::Pong => formatter.write_str("Pong"),
        }
    }
}

impl Record {
    pub fn decode(plaintext: &[u8]) -> Result<Self, ProtocolError> {
        let (record_type, body) = plaintext.split_first().ok_or(ProtocolError::ProtocolViolation)?;
        ProtocolError::violation_unless(plaintext.len() <= ProtocolLimits::MAXIMUM_RECORD_PLAINTEXT_BYTES)?;
        match *record_type {
            CONTROL_MESSAGE_TYPE => Self::decode_control_message(body),
            DATA_SEGMENT_TYPE => Self::decode_data_segment(body),
            CHUNK_END_TYPE => Self::decode_chunk_end(body),
            PING_TYPE => Self::decode_empty(body, Self::Ping),
            PONG_TYPE => Self::decode_empty(body, Self::Pong),
            _ => Err(ProtocolError::ProtocolViolation),
        }
    }

    pub fn encode(&self) -> Result<Vec<u8>, ProtocolError> {
        self.check_limits()?;
        let mut encoded = Vec::with_capacity(ProtocolLimits::MAXIMUM_RECORD_PLAINTEXT_BYTES.min(self.encoded_length()));
        match self {
            Self::ControlMessage { body } => {
                encoded.push(CONTROL_MESSAGE_TYPE);
                encoded.extend_from_slice(body);
            }
            Self::DataSegment(segment) => {
                encoded.push(DATA_SEGMENT_TYPE);
                encoded.extend_from_slice(&segment.entry_index.to_be_bytes());
                encoded.extend_from_slice(&segment.chunk_index.to_be_bytes());
                encoded.extend_from_slice(&segment.segment_offset.to_be_bytes());
                encoded.extend_from_slice(&segment.payload);
            }
            Self::ChunkEnd(chunk_end) => {
                encoded.push(CHUNK_END_TYPE);
                encoded.extend_from_slice(&chunk_end.entry_index.to_be_bytes());
                encoded.extend_from_slice(&chunk_end.chunk_index.to_be_bytes());
                encoded.extend_from_slice(&chunk_end.chunk_length.to_be_bytes());
                encoded.extend_from_slice(&chunk_end.blake3_digest);
            }
            Self::Ping => encoded.push(PING_TYPE),
            Self::Pong => encoded.push(PONG_TYPE),
        }
        Ok(encoded)
    }

    fn encoded_length(&self) -> usize {
        match self {
            Self::ControlMessage { body } => 1 + body.len(),
            Self::DataSegment(segment) => 1 + DATA_SEGMENT_HEADER_BYTES + segment.payload.len(),
            Self::ChunkEnd(_) => 1 + ProtocolLimits::CHUNK_END_BODY_BYTES,
            Self::Ping | Self::Pong => 1,
        }
    }

    pub fn check_limits(&self) -> Result<(), ProtocolError> {
        match self {
            Self::ControlMessage { body } => {
                let allowed = ProtocolLimits::MINIMUM_CONTROL_JSON_BYTES..=ProtocolLimits::MAXIMUM_CONTROL_JSON_BYTES;
                ProtocolError::violation_unless(allowed.contains(&body.len()))
            }
            Self::DataSegment(segment) => segment.check_limits(),
            Self::ChunkEnd(chunk_end) => chunk_end.check_limits(),
            Self::Ping | Self::Pong => Ok(()),
        }
    }

    pub fn check_transport_frame_length(frame_length: usize) -> Result<(), ProtocolError> {
        let allowed = ProtocolLimits::MINIMUM_TRANSPORT_FRAME_BYTES..=ProtocolLimits::MAXIMUM_TRANSPORT_FRAME_BYTES;
        ProtocolError::violation_unless(allowed.contains(&frame_length))
    }

    pub fn is_allowed_on(&self, session_kind: SessionKind) -> bool {
        match self {
            Self::DataSegment(_) | Self::ChunkEnd(_) => session_kind == SessionKind::TransferStream,
            Self::ControlMessage { .. } | Self::Ping | Self::Pong => true,
        }
    }

    fn decode_control_message(body: &[u8]) -> Result<Self, ProtocolError> {
        let record = Self::ControlMessage { body: body.to_vec() };
        record.check_limits()?;
        Ok(record)
    }

    fn decode_data_segment(body: &[u8]) -> Result<Self, ProtocolError> {
        let (header, payload) = body
            .split_at_checked(DATA_SEGMENT_HEADER_BYTES)
            .ok_or(ProtocolError::ProtocolViolation)?;
        let segment = DataSegment::builder()
            .entry_index(read_u32(header, 0)?)
            .chunk_index(read_u32(header, 4)?)
            .segment_offset(read_u32(header, 8)?)
            .payload(payload.to_vec())
            .build();
        segment.check_limits()?;
        Ok(Self::DataSegment(segment))
    }

    fn decode_chunk_end(body: &[u8]) -> Result<Self, ProtocolError> {
        ProtocolError::violation_unless(body.len() == ProtocolLimits::CHUNK_END_BODY_BYTES)?;
        let blake3_digest: [u8; 32] = body[12..].try_into().map_err(|_| ProtocolError::ProtocolViolation)?;
        let chunk_end = ChunkEnd::builder()
            .entry_index(read_u32(body, 0)?)
            .chunk_index(read_u32(body, 4)?)
            .chunk_length(read_u32(body, 8)?)
            .blake3_digest(blake3_digest)
            .build();
        chunk_end.check_limits()?;
        Ok(Self::ChunkEnd(chunk_end))
    }

    fn decode_empty(body: &[u8], record: Self) -> Result<Self, ProtocolError> {
        ProtocolError::violation_unless(body.is_empty())?;
        Ok(record)
    }
}

fn read_u32(bytes: &[u8], offset: usize) -> Result<u32, ProtocolError> {
    let field = bytes.get(offset..offset + 4).ok_or(ProtocolError::ProtocolViolation)?;
    let field: [u8; 4] = field.try_into().map_err(|_| ProtocolError::ProtocolViolation)?;
    Ok(u32::from_be_bytes(field))
}

#[cfg(test)]
mod tests {
    use super::Record;
    use crate::{ChunkEnd, DataSegment, ProtocolError};

    fn segment_of_chunk(chunk_index: u32) -> Record {
        Record::DataSegment(
            DataSegment::builder()
                .entry_index(0)
                .chunk_index(chunk_index)
                .segment_offset(0)
                .payload(vec![1])
                .build(),
        )
    }

    #[test]
    fn refuses_a_chunk_index_of_two_to_the_thirty_in_a_data_segment_at_once() {
        let mut bytes = vec![0x02, 0, 0, 0, 0];
        bytes.extend_from_slice(&(1_u32 << 30).to_be_bytes());
        bytes.extend_from_slice(&[0, 0, 0, 0, 1]);

        assert_eq!(Record::decode(&bytes), Err(ProtocolError::ProtocolViolation));
        assert!(segment_of_chunk((1 << 30) - 1).encode().is_ok());
        assert_eq!(
            segment_of_chunk(1 << 30).encode(),
            Err(ProtocolError::ProtocolViolation)
        );
    }

    #[test]
    fn refuses_a_chunk_index_of_two_to_the_thirty_in_a_chunk_end_at_once() {
        let chunk_end = ChunkEnd::builder()
            .entry_index(0)
            .chunk_index(1 << 30)
            .chunk_length(0)
            .blake3_digest([0; 32])
            .build();

        assert_eq!(
            Record::ChunkEnd(chunk_end).encode(),
            Err(ProtocolError::ProtocolViolation)
        );
    }
}
