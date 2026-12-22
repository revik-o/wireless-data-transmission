use crate::contract::{
    FLUSH_MODE_MASK, MAXIMUM_CHUNK_BYTES, MAXIMUM_STREAM_COUNT, RESUMABLE_FLAG,
    SESSION_HEADER_BYTES,
};
use crate::error::SpikeError;
use crate::flush_mode::FlushMode;

#[derive(Clone, Copy, Debug, PartialEq, Eq, bon::Builder)]
pub struct SessionHeader {
    pub total_bytes: u64,
    pub chunk_bytes: u32,
    pub stream_count: u16,
    pub stream_index: u16,
    pub batch_chunks: u32,
    pub flush_mode: FlushMode,
    #[builder(default)]
    pub resumable: bool,
}

impl SessionHeader {
    pub fn encode(&self) -> [u8; SESSION_HEADER_BYTES] {
        let mut bytes = [0u8; SESSION_HEADER_BYTES];
        bytes[0..8].copy_from_slice(&self.total_bytes.to_be_bytes());
        bytes[8..12].copy_from_slice(&self.chunk_bytes.to_be_bytes());
        bytes[12..14].copy_from_slice(&self.stream_count.to_be_bytes());
        bytes[14..16].copy_from_slice(&self.stream_index.to_be_bytes());
        bytes[16..20].copy_from_slice(&self.batch_chunks.to_be_bytes());
        let resumable_flag = if self.resumable { RESUMABLE_FLAG } else { 0 };
        bytes[20..24].copy_from_slice(&(self.flush_mode.to_wire() | resumable_flag).to_be_bytes());
        bytes
    }

    pub fn decode(bytes: &[u8]) -> Result<Self, SpikeError> {
        let fixed: &[u8; SESSION_HEADER_BYTES] =
            bytes
                .try_into()
                .map_err(|_| SpikeError::UnexpectedMessageLength {
                    description: "session header",
                    received_length: bytes.len(),
                    expected_length: SESSION_HEADER_BYTES,
                })?;
        let flush_word = u32::from_be_bytes(fixed[20..24].try_into().unwrap_or([0; 4]));
        let header = Self {
            total_bytes: u64::from_be_bytes(fixed[0..8].try_into().unwrap_or([0; 8])),
            chunk_bytes: u32::from_be_bytes(fixed[8..12].try_into().unwrap_or([0; 4])),
            stream_count: u16::from_be_bytes(fixed[12..14].try_into().unwrap_or([0; 2])),
            stream_index: u16::from_be_bytes(fixed[14..16].try_into().unwrap_or([0; 2])),
            batch_chunks: u32::from_be_bytes(fixed[16..20].try_into().unwrap_or([0; 4])),
            flush_mode: FlushMode::from_wire(flush_word & FLUSH_MODE_MASK)?,
            resumable: flush_word & !FLUSH_MODE_MASK == RESUMABLE_FLAG,
        };
        if flush_word & !FLUSH_MODE_MASK & !RESUMABLE_FLAG != 0 {
            return Err(SpikeError::InvalidSessionHeader {
                reason: "unknown header flags",
            });
        }
        header.validate()?;
        Ok(header)
    }

    fn validate(&self) -> Result<(), SpikeError> {
        let reason = if self.chunk_bytes == 0 || self.chunk_bytes > MAXIMUM_CHUNK_BYTES {
            Some("chunk size out of range")
        } else if self.stream_count == 0 || self.stream_count > MAXIMUM_STREAM_COUNT {
            Some("stream count out of range")
        } else if self.stream_index >= self.stream_count {
            Some("stream index out of range")
        } else if self.batch_chunks == 0 {
            Some("batch size must be at least one chunk")
        } else {
            None
        };
        match reason {
            Some(reason) => Err(SpikeError::InvalidSessionHeader { reason }),
            None => Ok(()),
        }
    }

    pub fn same_session_as(&self, other: &SessionHeader) -> bool {
        self.total_bytes == other.total_bytes
            && self.chunk_bytes == other.chunk_bytes
            && self.stream_count == other.stream_count
            && self.batch_chunks == other.batch_chunks
            && self.flush_mode == other.flush_mode
            && self.resumable == other.resumable
    }

    pub fn chunk_count(&self) -> u64 {
        self.total_bytes.div_ceil(u64::from(self.chunk_bytes))
    }

    pub fn chunk_offset(&self, chunk_index: u64) -> u64 {
        chunk_index * u64::from(self.chunk_bytes)
    }

    pub fn chunk_length(&self, chunk_index: u64) -> u32 {
        let remaining = self.total_bytes - self.chunk_offset(chunk_index);
        u32::try_from(remaining.min(u64::from(self.chunk_bytes))).unwrap_or(self.chunk_bytes)
    }

    pub fn stream_chunk_count(&self) -> u64 {
        let stream_index = u64::from(self.stream_index);
        let stream_count = u64::from(self.stream_count);
        let chunk_count = self.chunk_count();
        if chunk_count <= stream_index {
            0
        } else {
            (chunk_count - stream_index).div_ceil(stream_count)
        }
    }

    pub fn stream_chunk_index(&self, position: u64) -> u64 {
        u64::from(self.stream_index) + position * u64::from(self.stream_count)
    }

    pub fn is_batch_boundary(&self, position: u64) -> bool {
        let processed = position + 1;
        processed.is_multiple_of(u64::from(self.batch_chunks))
            || processed == self.stream_chunk_count()
    }

    pub fn validate_resume_position(&self, position: u64) -> Result<u64, SpikeError> {
        let chunk_count = self.stream_chunk_count();
        let is_batch_aligned = position.is_multiple_of(u64::from(self.batch_chunks));
        if position > chunk_count || (!is_batch_aligned && position != chunk_count) {
            return Err(SpikeError::InvalidResumePosition {
                position,
                chunk_count,
            });
        }
        Ok(position)
    }

    pub fn batch_first_position(&self, batch_number: u64) -> u64 {
        batch_number * u64::from(self.batch_chunks)
    }

    pub fn batch_last_position(&self, batch_number: u64) -> u64 {
        ((batch_number + 1) * u64::from(self.batch_chunks)).min(self.stream_chunk_count()) - 1
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn header(
        total_bytes: u64,
        chunk_bytes: u32,
        stream_count: u16,
        stream_index: u16,
    ) -> SessionHeader {
        SessionHeader::builder()
            .total_bytes(total_bytes)
            .chunk_bytes(chunk_bytes)
            .stream_count(stream_count)
            .stream_index(stream_index)
            .batch_chunks(8)
            .flush_mode(FlushMode::Batch)
            .build()
    }

    #[test]
    fn encodes_every_field_big_endian_in_24_bytes() {
        let encoded = SessionHeader::builder()
            .total_bytes(0x0102_0304_0506_0708)
            .chunk_bytes(0x0090_A0B0)
            .stream_count(4)
            .stream_index(3)
            .batch_chunks(8)
            .flush_mode(FlushMode::Batch)
            .build()
            .encode();

        assert_eq!(
            encoded,
            [
                1, 2, 3, 4, 5, 6, 7, 8, 0x00, 0x90, 0xA0, 0xB0, 0, 4, 0, 3, 0, 0, 0, 8, 0, 0, 0, 2
            ]
        );
    }

    #[test]
    fn round_trips() {
        let original = header(1 << 30, 4 << 20, 4, 2);

        assert_eq!(SessionHeader::decode(&original.encode()).unwrap(), original);
    }

    #[test]
    fn the_resumable_flag_round_trips_and_keeps_the_flush_mode() {
        let original = SessionHeader::builder()
            .total_bytes(100)
            .chunk_bytes(10)
            .stream_count(2)
            .stream_index(1)
            .batch_chunks(4)
            .flush_mode(FlushMode::Chunk)
            .resumable(true)
            .build();

        let decoded = SessionHeader::decode(&original.encode()).unwrap();

        assert_eq!(decoded, original);
        assert_eq!(original.encode()[21..24], [0, 1, 1]);
    }

    #[test]
    fn accepts_batch_aligned_and_final_resume_positions() {
        let stream = header(11 * 1024, 1024, 1, 0);

        assert_eq!(stream.validate_resume_position(0).unwrap(), 0);
        assert_eq!(stream.validate_resume_position(8).unwrap(), 8);
        assert_eq!(stream.validate_resume_position(11).unwrap(), 11);
    }

    #[test]
    fn rejects_unaligned_and_out_of_range_resume_positions() {
        let stream = header(11 * 1024, 1024, 1, 0);

        assert!(stream.validate_resume_position(3).is_err());
        assert!(stream.validate_resume_position(16).is_err());
        assert!(stream.validate_resume_position(12).is_err());
    }

    #[test]
    fn rejects_unknown_header_flags() {
        let mut bytes = header(100, 10, 2, 0).encode();
        bytes[21] = 2;
        assert!(SessionHeader::decode(&bytes).is_err());
    }

    #[test]
    fn rejects_a_wrong_length() {
        assert!(SessionHeader::decode(&[0u8; 23]).is_err());
    }

    #[test]
    fn rejects_invalid_fields() {
        let mut bytes = header(100, 10, 2, 0).encode();
        bytes[14..16].copy_from_slice(&2u16.to_be_bytes());
        assert!(SessionHeader::decode(&bytes).is_err());
        let mut bytes = header(100, 10, 2, 0).encode();
        bytes[16..20].copy_from_slice(&0u32.to_be_bytes());
        assert!(SessionHeader::decode(&bytes).is_err());
        let mut bytes = header(100, 10, 2, 0).encode();
        bytes[8..12].copy_from_slice(&0u32.to_be_bytes());
        assert!(SessionHeader::decode(&bytes).is_err());
        let mut bytes = header(100, 10, 2, 0).encode();
        bytes[20..24].copy_from_slice(&9u32.to_be_bytes());
        assert!(SessionHeader::decode(&bytes).is_err());
    }

    #[test]
    fn splits_chunks_round_robin_with_a_short_last_chunk() {
        let first = header(10 * 1024 + 5, 1024, 4, 0);
        let second = header(10 * 1024 + 5, 1024, 4, 1);
        let third = header(10 * 1024 + 5, 1024, 4, 2);

        assert_eq!(first.chunk_count(), 11);
        assert_eq!(first.stream_chunk_count(), 3);
        assert_eq!(second.stream_chunk_count(), 3);
        assert_eq!(third.stream_chunk_count(), 3);
        assert_eq!(header(10 * 1024 + 5, 1024, 4, 3).stream_chunk_count(), 2);
        assert_eq!(third.stream_chunk_index(2), 10);
        assert_eq!(third.chunk_length(10), 5);
        assert_eq!(third.chunk_length(2), 1024);
        assert_eq!(third.chunk_offset(10), 10 * 1024);
    }

    #[test]
    fn streams_without_chunks_have_a_zero_count() {
        assert_eq!(header(1024, 1024, 4, 3).stream_chunk_count(), 0);
    }

    #[test]
    fn batch_boundaries_include_the_last_chunk() {
        let stream = header(11 * 1024, 1024, 1, 0);

        assert!(!stream.is_batch_boundary(0));
        assert!(stream.is_batch_boundary(7));
        assert!(!stream.is_batch_boundary(9));
        assert!(stream.is_batch_boundary(10));
        assert_eq!(stream.batch_last_position(0), 7);
        assert_eq!(stream.batch_last_position(1), 10);
        assert_eq!(stream.batch_first_position(1), 8);
    }

    #[test]
    fn offsets_use_sixty_four_bit_arithmetic() {
        let large = header(1 << 40, 8 << 20, 1, 0);

        assert_eq!(large.chunk_offset(513), 513 * 8_388_608);
        assert_eq!(large.chunk_offset(513), 4_303_355_904);
    }
}
