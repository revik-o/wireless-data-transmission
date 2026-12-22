use serde::{Deserialize, Serialize};

use crate::ProtocolError;

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(try_from = "u64")]
pub struct BoundedInteger<const MINIMUM: u64, const MAXIMUM: u64>(u64);

impl<const MINIMUM: u64, const MAXIMUM: u64> BoundedInteger<MINIMUM, MAXIMUM> {
    pub fn new(value: u64) -> Result<Self, ProtocolError> {
        if (MINIMUM..=MAXIMUM).contains(&value) {
            return Ok(Self(value));
        }
        Err(ProtocolError::IntegerOutOfRange {
            value,
            minimum: MINIMUM,
            maximum: MAXIMUM,
        })
    }

    pub fn get(self) -> u64 {
        self.0
    }
}

impl<const MINIMUM: u64, const MAXIMUM: u64> TryFrom<u64> for BoundedInteger<MINIMUM, MAXIMUM> {
    type Error = ProtocolError;

    fn try_from(value: u64) -> Result<Self, Self::Error> {
        Self::new(value)
    }
}

#[cfg(test)]
mod tests {
    use super::BoundedInteger;
    use crate::ProtocolError;

    #[test]
    fn accepts_both_ends_of_the_range() {
        assert_eq!(BoundedInteger::<1, 4>::new(1).map(BoundedInteger::get), Ok(1));
        assert_eq!(BoundedInteger::<1, 4>::new(4).map(BoundedInteger::get), Ok(4));
    }

    #[test]
    fn rejects_one_below_and_one_above_the_range() {
        let below = ProtocolError::IntegerOutOfRange {
            value: 0,
            minimum: 1,
            maximum: 4,
        };
        let above = ProtocolError::IntegerOutOfRange {
            value: 5,
            minimum: 1,
            maximum: 4,
        };

        assert_eq!(BoundedInteger::<1, 4>::new(0), Err(below));
        assert_eq!(BoundedInteger::<1, 4>::new(5), Err(above));
    }
}
