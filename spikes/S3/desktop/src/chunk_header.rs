use crate::contract::CHUNK_HEADER_BYTES;
use crate::error::SpikeError;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct ChunkHeader {
    pub chunk_index: u64,
    pub chunk_length: u32,
}

impl ChunkHeader {
    pub fn encode(&self) -> [u8; CHUNK_HEADER_BYTES] {
        let mut bytes = [0u8; CHUNK_HEADER_BYTES];
        bytes[0..8].copy_from_slice(&self.chunk_index.to_be_bytes());
        bytes[8..12].copy_from_slice(&self.chunk_length.to_be_bytes());
        bytes
    }

    pub fn decode(bytes: &[u8]) -> Result<Self, SpikeError> {
        let fixed: &[u8; CHUNK_HEADER_BYTES] =
            bytes
                .try_into()
                .map_err(|_| SpikeError::UnexpectedMessageLength {
                    description: "chunk header",
                    received_length: bytes.len(),
                    expected_length: CHUNK_HEADER_BYTES,
                })?;
        Ok(Self {
            chunk_index: u64::from_be_bytes(fixed[0..8].try_into().unwrap_or([0; 8])),
            chunk_length: u32::from_be_bytes(fixed[8..12].try_into().unwrap_or([0; 4])),
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn encodes_big_endian() {
        let header = ChunkHeader {
            chunk_index: 0x0102_0304_0506_0708,
            chunk_length: 0x0A0B_0C0D,
        };

        assert_eq!(
            header.encode(),
            [1, 2, 3, 4, 5, 6, 7, 8, 0x0A, 0x0B, 0x0C, 0x0D]
        );
    }

    #[test]
    fn round_trips() {
        let header = ChunkHeader {
            chunk_index: 513,
            chunk_length: 8_388_608,
        };

        assert_eq!(ChunkHeader::decode(&header.encode()).unwrap(), header);
    }

    #[test]
    fn rejects_a_wrong_length() {
        assert!(ChunkHeader::decode(&[0u8; 11]).is_err());
    }
}
