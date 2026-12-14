use serde::{Deserialize, Serialize};
use specta::datatype::DataType;
use specta::{Type, Types};
use wdt_protocol::SafeJsonInteger;

use crate::ContractError;

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(transparent)]
pub struct SafeUnsignedInteger(SafeJsonInteger);

impl SafeUnsignedInteger {
    pub fn new(value: u64) -> Result<Self, ContractError> {
        Ok(Self(SafeJsonInteger::new(value)?))
    }

    pub fn get(self) -> u64 {
        self.0.get()
    }
}

impl Type for SafeUnsignedInteger {
    fn definition(types: &mut Types) -> DataType {
        specta_typescript::Number::<()>::definition(types)
    }
}

#[cfg(test)]
mod tests {
    use super::SafeUnsignedInteger;

    const LARGEST_SAFE_VALUE: u64 = 9_007_199_254_740_991;

    #[test]
    fn accepts_the_largest_value_javascript_represents_exactly() {
        let integer = SafeUnsignedInteger::new(LARGEST_SAFE_VALUE).unwrap();

        assert_eq!(integer.get(), LARGEST_SAFE_VALUE);
    }

    #[test]
    fn rejects_the_first_value_above_two_to_the_fifty_third_minus_one() {
        assert!(SafeUnsignedInteger::new(LARGEST_SAFE_VALUE + 1).is_err());
        assert!(SafeUnsignedInteger::new(u64::MAX).is_err());
    }

    #[test]
    fn serializes_as_a_plain_json_number() {
        let integer = SafeUnsignedInteger::new(LARGEST_SAFE_VALUE).unwrap();

        assert_eq!(serde_json::to_string(&integer).unwrap(), "9007199254740991");
    }

    #[test]
    fn deserializes_the_boundary_value() {
        let integer: SafeUnsignedInteger = serde_json::from_str("9007199254740991").unwrap();

        assert_eq!(integer.get(), LARGEST_SAFE_VALUE);
    }

    #[test]
    fn deserialize_rejects_the_first_value_above_the_boundary() {
        let outcome = serde_json::from_str::<SafeUnsignedInteger>("9007199254740992");

        assert!(outcome.is_err());
    }

    #[test]
    fn deserialize_rejects_negative_numbers() {
        assert!(serde_json::from_str::<SafeUnsignedInteger>("-1").is_err());
    }

    #[test]
    fn deserialize_accepts_zero() {
        let integer: SafeUnsignedInteger = serde_json::from_str("0").unwrap();

        assert_eq!(integer.get(), 0);
    }
}
