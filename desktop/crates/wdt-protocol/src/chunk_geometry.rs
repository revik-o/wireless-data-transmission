use crate::ProtocolLimits;

pub struct ChunkGeometry;

impl ChunkGeometry {
    pub fn chunk_count(entry_size_bytes: u64) -> u64 {
        entry_size_bytes.div_ceil(ProtocolLimits::CHUNK_SIZE_BYTES).max(1)
    }

    pub fn chunk_length(entry_size_bytes: u64, chunk_index: u64) -> u64 {
        let chunk_start = chunk_index.saturating_mul(ProtocolLimits::CHUNK_SIZE_BYTES);
        entry_size_bytes
            .saturating_sub(chunk_start)
            .min(ProtocolLimits::CHUNK_SIZE_BYTES)
    }

    pub fn file_offset(chunk_index: u32, segment_offset: u32) -> u64 {
        u64::from(chunk_index) * ProtocolLimits::CHUNK_SIZE_BYTES + u64::from(segment_offset)
    }
}

#[cfg(test)]
mod tests {
    use super::ChunkGeometry;

    const EIGHT_MEBIBYTES: u64 = 8_388_608;

    #[test]
    fn a_zero_byte_file_has_one_empty_chunk() {
        assert_eq!(ChunkGeometry::chunk_count(0), 1);
        assert_eq!(ChunkGeometry::chunk_length(0, 0), 0);
    }

    #[test]
    fn eight_mebibytes_plus_one_byte_has_a_full_and_a_one_byte_chunk() {
        assert_eq!(ChunkGeometry::chunk_count(EIGHT_MEBIBYTES + 1), 2);
        assert_eq!(ChunkGeometry::chunk_length(EIGHT_MEBIBYTES + 1, 0), EIGHT_MEBIBYTES);
        assert_eq!(ChunkGeometry::chunk_length(EIGHT_MEBIBYTES + 1, 1), 1);
    }

    #[test]
    fn the_largest_entry_has_two_to_the_thirty_chunks() {
        assert_eq!(ChunkGeometry::chunk_count((1 << 53) - 1), 1 << 30);
    }

    #[test]
    fn file_offsets_use_sixty_four_bits_from_chunk_five_hundred_twelve() {
        assert_eq!(ChunkGeometry::file_offset(512, 0), 4_294_967_296);
    }
}
