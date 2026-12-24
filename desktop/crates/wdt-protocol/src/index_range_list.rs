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

    pub fn ranges(&self) -> &[IndexRange<MAXIMUM>] {
        &self.0
    }

    pub fn contains(&self, index: u64) -> bool {
        let position = self.0.partition_point(|range| range.last() < index);
        self.0.get(position).is_some_and(|range| range.contains(index))
    }

    pub fn intersects<const OTHER_MINIMUM_ITEMS: usize, const OTHER_MAXIMUM_ITEMS: usize>(
        &self,
        other: &IndexRangeList<MAXIMUM, OTHER_MINIMUM_ITEMS, OTHER_MAXIMUM_ITEMS>,
    ) -> bool {
        let (mut ranges, mut other_ranges) = (self.ranges(), other.ranges());
        while let ([range, rest @ ..], [other_range, other_rest @ ..]) = (ranges, other_ranges) {
            if range.last() < other_range.first() {
                ranges = rest;
            } else if other_range.last() < range.first() {
                other_ranges = other_rest;
            } else {
                return true;
            }
        }
        false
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

    const INDEX_COUNT: u64 = 10;

    type SmallRanges = IndexRangeList<{ INDEX_COUNT - 1 }, 0, { usize::MAX }>;

    fn list_of(members: u32) -> SmallRanges {
        let is_member = |index: u64| index < INDEX_COUNT && members & (1 << index) != 0;
        let ranges = (0..INDEX_COUNT)
            .filter(|first| is_member(*first) && (*first == 0 || !is_member(first - 1)))
            .map(|first| {
                let last = (first..INDEX_COUNT).find(|last| !is_member(last + 1)).unwrap();
                IndexRange::new(first, last).unwrap()
            })
            .collect();
        SmallRanges::new(ranges).unwrap()
    }

    #[test]
    fn contains_and_intersects_agree_with_sets_for_every_pair_of_lists_over_ten_indexes() {
        let lists: Vec<(u32, SmallRanges)> = (0..1 << INDEX_COUNT)
            .map(|members| (members, list_of(members)))
            .collect();
        for (members, list) in &lists {
            for index in 0..=INDEX_COUNT {
                assert_eq!(list.contains(index), members & (1 << index) != 0, "{members:b} {index}");
            }
            for (other_members, other) in &lists {
                assert_eq!(
                    list.intersects(other),
                    members & other_members != 0,
                    "{members:b} {other_members:b}"
                );
            }
        }
    }
}
