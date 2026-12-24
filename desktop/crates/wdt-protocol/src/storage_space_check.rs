use crate::{ProtocolLimits, SafeJsonInteger};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct StorageSpaceCheck {
    required_bytes: SafeJsonInteger,
    available_bytes: SafeJsonInteger,
}

#[bon::bon]
impl StorageSpaceCheck {
    #[builder]
    pub fn new(expected_bytes: u64, free_bytes: u64) -> Self {
        Self {
            required_bytes: SafeJsonInteger::saturating(
                expected_bytes.saturating_add(ProtocolLimits::FREE_SPACE_RESERVE_BYTES),
            ),
            available_bytes: SafeJsonInteger::saturating(free_bytes),
        }
    }

    pub fn required_bytes(self) -> SafeJsonInteger {
        self.required_bytes
    }

    pub fn available_bytes(self) -> SafeJsonInteger {
        self.available_bytes
    }

    pub fn is_sufficient(self) -> bool {
        self.available_bytes >= self.required_bytes
    }
}

#[cfg(test)]
mod tests {
    use super::StorageSpaceCheck;

    const LARGEST_SAFE_VALUE: u64 = 9_007_199_254_740_991;
    const RESERVE_BYTES: u64 = 128 * 1024 * 1024;

    fn check(expected_bytes: u64, free_bytes: u64) -> StorageSpaceCheck {
        StorageSpaceCheck::builder()
            .expected_bytes(expected_bytes)
            .free_bytes(free_bytes)
            .build()
    }

    #[test]
    fn needs_the_expected_bytes_and_the_reserve() {
        let exactly_enough = check(1_000, 1_000 + RESERVE_BYTES);
        let one_byte_short = check(1_000, 999 + RESERVE_BYTES);

        assert_eq!(exactly_enough.required_bytes().get(), 1_000 + RESERVE_BYTES);
        assert_eq!(exactly_enough.available_bytes().get(), 1_000 + RESERVE_BYTES);
        assert!(exactly_enough.is_sufficient());
        assert!(!one_byte_short.is_sufficient());
    }

    #[test]
    fn caps_both_sides_at_two_to_the_fifty_third_minus_one_before_comparing_them() {
        for expected_bytes in [LARGEST_SAFE_VALUE - RESERVE_BYTES + 1, LARGEST_SAFE_VALUE, u64::MAX] {
            let check = check(expected_bytes, u64::MAX);

            assert_eq!(check.required_bytes().get(), LARGEST_SAFE_VALUE, "{expected_bytes}");
            assert_eq!(check.available_bytes().get(), LARGEST_SAFE_VALUE, "{expected_bytes}");
            assert!(check.is_sufficient(), "{expected_bytes}");
        }
        assert!(check(u64::MAX, LARGEST_SAFE_VALUE).is_sufficient());
        assert!(!check(u64::MAX, LARGEST_SAFE_VALUE - 1).is_sufficient());
    }
}
