use crate::contract::{BYTES_PER_MEBIBYTE, PAYLOAD_MODULUS, PAYLOAD_MULTIPLIER, PAYLOAD_OFFSET};

const REPETITIONS: usize = 260;

pub fn payload_byte(index: u64) -> u8 {
    u8::try_from(
        ((index % PAYLOAD_MODULUS) * PAYLOAD_MULTIPLIER + PAYLOAD_OFFSET) % PAYLOAD_MODULUS,
    )
    .unwrap_or(0)
}

pub struct PayloadPattern {
    repeated_period: Vec<u8>,
}

impl PayloadPattern {
    pub fn new() -> Self {
        let period = PAYLOAD_MODULUS as usize;
        let repeated_period = (0..period * REPETITIONS)
            .map(|index| payload_byte(index as u64))
            .collect();
        Self { repeated_period }
    }

    pub fn fill(&self, file_offset: u64, destination: &mut [u8]) {
        let period = PAYLOAD_MODULUS as usize;
        let mut position = (file_offset % PAYLOAD_MODULUS) as usize;
        let mut written = 0;
        while written < destination.len() {
            let run = (destination.len() - written).min(self.repeated_period.len() - position);
            destination[written..written + run]
                .copy_from_slice(&self.repeated_period[position..position + run]);
            written += run;
            position = (position + run) % period;
        }
    }
}

impl Default for PayloadPattern {
    fn default() -> Self {
        Self::new()
    }
}

pub fn expected_digest(total_bytes: u64) -> [u8; 32] {
    let pattern = PayloadPattern::new();
    let mut hasher = blake3::Hasher::new();
    let mut buffer = vec![0u8; BYTES_PER_MEBIBYTE as usize];
    let mut offset = 0u64;
    while offset < total_bytes {
        let length = (total_bytes - offset).min(BYTES_PER_MEBIBYTE) as usize;
        pattern.fill(offset, &mut buffer[..length]);
        hasher.update(&buffer[..length]);
        offset += length as u64;
    }
    *hasher.finalize().as_bytes()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn follows_the_contract_formula() {
        assert_eq!(payload_byte(0), 7);
        assert_eq!(payload_byte(1), 38);
        assert_eq!(payload_byte(8), 255 % 251);
        assert_eq!(payload_byte(251), 7);
        assert_eq!(
            payload_byte(4_303_355_904),
            ((4_303_355_904u64 * 31 + 7) % 251) as u8
        );
    }

    #[test]
    fn fill_matches_the_formula_at_arbitrary_offsets() {
        let pattern = PayloadPattern::new();
        for offset in [0u64, 1, 250, 251, 252, 70_000, 4_303_355_904] {
            let mut buffer = vec![0u8; 200_000];

            pattern.fill(offset, &mut buffer);

            for (position, byte) in buffer.iter().enumerate() {
                assert_eq!(*byte, payload_byte(offset + position as u64));
            }
        }
    }

    #[test]
    fn digest_of_a_small_payload_matches_a_direct_computation() {
        let direct: Vec<u8> = (0..3_000_000u64).map(payload_byte).collect();

        assert_eq!(
            expected_digest(3_000_000),
            *blake3::hash(&direct).as_bytes()
        );
    }
}
