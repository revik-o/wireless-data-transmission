use serde::{Deserialize, Serialize};

use crate::{IndexRange, ProtocolError};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(try_from = "Vec<IndexRange<MAXIMUM>>")]
pub struct IndexRangeList<const MAXIMUM: u64, const MINIMUM_ITEMS: usize, const MAXIMUM_ITEMS: usize>(
    Vec<IndexRange<MAXIMUM>>,
);

impl<const MAXIMUM: u64, const MINIMUM_ITEMS: usize, const MAXIMUM_ITEMS: usize>
    IndexRangeList<MAXIMUM, MINIMUM_ITEMS, MAXIMUM_ITEMS>
{
    pub fn new(ranges: Vec<IndexRange<MAXIMUM>>) -> Result<Self, ProtocolError> {
        let is_ascending_and_apart = ranges.windows(2).all(|pair| pair[0].last() + 1 < pair[1].first());
        ProtocolError::invalid_unless(
            (MINIMUM_ITEMS..=MAXIMUM_ITEMS).contains(&ranges.len()) && is_ascending_and_apart,
            "index ranges are out of order, touch each other or exceed their count",
        )?;
        Ok(Self(ranges))
    }

    pub fn contains(&self, index: u64) -> bool {
        self.0.iter().any(|range| range.contains(index))
    }

    pub fn intersects<const OTHER_MINIMUM_ITEMS: usize, const OTHER_MAXIMUM_ITEMS: usize>(
        &self,
        other: &IndexRangeList<MAXIMUM, OTHER_MINIMUM_ITEMS, OTHER_MAXIMUM_ITEMS>,
    ) -> bool {
        self.0.iter().any(|range| {
            other
                .0
                .iter()
                .any(|other_range| range.first() <= other_range.last() && other_range.first() <= range.last())
        })
    }
}

impl<const MAXIMUM: u64, const MINIMUM_ITEMS: usize, const MAXIMUM_ITEMS: usize> TryFrom<Vec<IndexRange<MAXIMUM>>>
    for IndexRangeList<MAXIMUM, MINIMUM_ITEMS, MAXIMUM_ITEMS>
{
    type Error = ProtocolError;

    fn try_from(ranges: Vec<IndexRange<MAXIMUM>>) -> Result<Self, Self::Error> {
        Self::new(ranges)
    }
}

#[cfg(test)]
mod tests {
    use super::IndexRangeList;
    use crate::IndexRange;

    type Ranges = IndexRangeList<100, 0, 4>;

    fn ranges(bounds: &[(u64, u64)]) -> Result<Ranges, crate::ProtocolError> {
        Ranges::new(
            bounds
                .iter()
                .map(|(first, last)| IndexRange::new(*first, *last).unwrap())
                .collect(),
        )
    }

    #[test]
    fn rejects_a_range_whose_first_is_above_its_last() {
        assert!(IndexRange::<100>::new(5, 4).is_err());
    }

    #[test]
    fn rejects_overlapping_touching_and_descending_ranges() {
        assert!(ranges(&[(0, 5), (5, 8)]).is_err());
        assert!(ranges(&[(0, 5), (6, 8)]).is_err());
        assert!(ranges(&[(7, 8), (0, 2)]).is_err());
    }

    #[test]
    fn accepts_ranges_with_a_gap_and_finds_members_and_intersections() {
        let list = ranges(&[(0, 5), (7, 8)]).unwrap();

        assert!(list.contains(7));
        assert!(!list.contains(6));
        assert!(list.intersects(&ranges(&[(8, 9)]).unwrap()));
        assert!(!list.intersects(&ranges(&[(6, 6)]).unwrap()));
    }
}
