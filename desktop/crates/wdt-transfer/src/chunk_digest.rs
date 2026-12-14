#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct ChunkDigest([u8; 32]);

impl ChunkDigest {
    pub fn of(chunk_bytes: &[u8]) -> Self {
        Self(*blake3::hash(chunk_bytes).as_bytes())
    }

    pub fn as_bytes(&self) -> &[u8; 32] {
        &self.0
    }

    pub fn to_hexadecimal(&self) -> String {
        blake3::Hash::from_bytes(self.0).to_hex().to_string()
    }
}

#[cfg(test)]
mod tests {
    use super::ChunkDigest;

    #[test]
    fn digest_of_empty_chunk_is_the_blake3_empty_input_digest() {
        let digest = ChunkDigest::of(&[]);

        assert_eq!(
            digest.to_hexadecimal(),
            "af1349b9f5f9a1a6a0404dea36dcc9499bcb25c9adc112b7cc9a93cae41f3262"
        );
    }

    #[test]
    fn different_chunks_have_different_digests() {
        assert_ne!(ChunkDigest::of(b"first chunk"), ChunkDigest::of(b"second chunk"));
    }
}
