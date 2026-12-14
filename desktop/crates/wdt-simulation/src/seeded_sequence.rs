#[derive(Clone, Debug)]
pub struct SeededSequence {
    state: u64,
}

impl SeededSequence {
    pub fn from_seed(seed: u64) -> Self {
        Self { state: seed }
    }

    pub fn next_value(&mut self) -> u64 {
        self.state = self.state.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut mixed = self.state;
        mixed = (mixed ^ (mixed >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        mixed = (mixed ^ (mixed >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        mixed ^ (mixed >> 31)
    }
}

#[cfg(test)]
mod tests {
    use super::SeededSequence;

    #[test]
    fn same_seed_replays_the_same_sequence() {
        let mut first = SeededSequence::from_seed(42);
        let mut second = SeededSequence::from_seed(42);

        let first_values: Vec<u64> = (0..8).map(|_| first.next_value()).collect();
        let second_values: Vec<u64> = (0..8).map(|_| second.next_value()).collect();

        assert_eq!(first_values, second_values);
    }

    #[test]
    fn different_seeds_diverge() {
        let mut first = SeededSequence::from_seed(1);
        let mut second = SeededSequence::from_seed(2);

        assert_ne!(first.next_value(), second.next_value());
    }

    #[test]
    fn seed_zero_matches_the_splitmix64_reference_value() {
        let mut sequence = SeededSequence::from_seed(0);

        assert_eq!(sequence.next_value(), 0xE220_A839_7B1D_CDAF);
    }
}
