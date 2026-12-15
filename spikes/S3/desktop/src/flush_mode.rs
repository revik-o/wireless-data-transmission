use clap::ValueEnum;
use serde::Serialize;

use crate::error::SpikeError;

#[derive(Clone, Copy, Debug, PartialEq, Eq, ValueEnum, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum FlushMode {
    None,
    Chunk,
    Batch,
}

impl FlushMode {
    pub fn to_wire(self) -> u32 {
        match self {
            FlushMode::None => 0,
            FlushMode::Chunk => 1,
            FlushMode::Batch => 2,
        }
    }

    pub fn from_wire(value: u32) -> Result<Self, SpikeError> {
        match value {
            0 => Ok(FlushMode::None),
            1 => Ok(FlushMode::Chunk),
            2 => Ok(FlushMode::Batch),
            _ => Err(SpikeError::InvalidSessionHeader {
                reason: "unknown flush mode",
            }),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn wire_values_round_trip() {
        for mode in [FlushMode::None, FlushMode::Chunk, FlushMode::Batch] {
            assert_eq!(FlushMode::from_wire(mode.to_wire()).unwrap(), mode);
        }
    }

    #[test]
    fn rejects_an_unknown_wire_value() {
        assert!(FlushMode::from_wire(3).is_err());
    }
}
