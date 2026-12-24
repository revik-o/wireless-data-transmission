use serde::{Deserialize, Serialize};

use crate::{ProtocolError, ProtocolLimits};

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(try_from = "u64", into = "u64")]
pub struct SafeJsonInteger(u64);

impl SafeJsonInteger {
    pub fn new(value: u64) -> Result<Self, ProtocolError> {
        if value > ProtocolLimits::MAXIMUM_JSON_INTEGER {
            return Err(ProtocolError::IntegerExceedsSafeRange {
                value,
                maximum: ProtocolLimits::MAXIMUM_JSON_INTEGER,
            });
        }
        Ok(Self(value))
    }

    pub fn saturating(value: u64) -> Self {
        Self(value.min(ProtocolLimits::MAXIMUM_JSON_INTEGER))
    }

    pub fn get(self) -> u64 {
        self.0
    }
}

impl TryFrom<u64> for SafeJsonInteger {
    type Error = ProtocolError;

    fn try_from(value: u64) -> Result<Self, Self::Error> {
        Self::new(value)
    }
}

impl From<SafeJsonInteger> for u64 {
    fn from(safe_json_integer: SafeJsonInteger) -> Self {
        safe_json_integer.0
    }
}

#[cfg(test)]
mod tests {
    use super::SafeJsonInteger;
    use crate::ProtocolError;

    const LARGEST_SAFE_VALUE: u64 = 9_007_199_254_740_991;

    #[test]
    fn accepts_two_to_the_fifty_third_minus_one() {
        assert_eq!(
            SafeJsonInteger::new(LARGEST_SAFE_VALUE).unwrap().get(),
            LARGEST_SAFE_VALUE
        );
    }

    #[test]
    fn rejects_two_to_the_fifty_third() {
        assert_eq!(
            SafeJsonInteger::new(LARGEST_SAFE_VALUE + 1),
            Err(ProtocolError::IntegerExceedsSafeRange {
                value: LARGEST_SAFE_VALUE + 1,
                maximum: LARGEST_SAFE_VALUE
            })
        );
    }

    #[test]
    fn serializes_as_a_plain_json_number() {
        let integer = SafeJsonInteger::new(LARGEST_SAFE_VALUE).unwrap();

        assert_eq!(serde_json::to_string(&integer).unwrap(), "9007199254740991");
    }

    #[test]
    fn deserialize_rejects_values_above_the_boundary_and_negative_numbers() {
        assert!(serde_json::from_str::<SafeJsonInteger>("9007199254740992").is_err());
        assert!(serde_json::from_str::<SafeJsonInteger>("-1").is_err());
    }

    #[test]
    fn deserialize_accepts_the_boundary_and_zero() {
        assert_eq!(
            serde_json::from_str::<SafeJsonInteger>("9007199254740991")
                .unwrap()
                .get(),
            LARGEST_SAFE_VALUE
        );
        assert_eq!(serde_json::from_str::<SafeJsonInteger>("0").unwrap().get(), 0);
    }
}
