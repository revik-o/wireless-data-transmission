use serde::{Deserialize, Serialize};

use crate::ProtocolError;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(try_from = "[u64; 2]")]
pub struct IndexRange<const MAXIMUM: u64>([u64; 2]);

impl<const MAXIMUM: u64> IndexRange<MAXIMUM> {
    pub fn new(first: u64, last: u64) -> Result<Self, ProtocolError> {
        ProtocolError::invalid_unless(first <= last && last <= MAXIMUM, "index range is reversed or too large")?;
        Ok(Self([first, last]))
    }

    pub fn first(self) -> u64 {
        self.0[0]
    }

    pub fn last(self) -> u64 {
        self.0[1]
    }

    pub fn contains(self, index: u64) -> bool {
        (self.first()..=self.last()).contains(&index)
    }
}

impl<const MAXIMUM: u64> TryFrom<[u64; 2]> for IndexRange<MAXIMUM> {
    type Error = ProtocolError;

    fn try_from(bounds: [u64; 2]) -> Result<Self, Self::Error> {
        Self::new(bounds[0], bounds[1])
    }
}
