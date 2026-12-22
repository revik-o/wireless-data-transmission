use std::ops::Deref;

use serde::{Deserialize, Serialize};

use crate::ProtocolError;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(try_from = "Vec<Element>")]
pub struct BoundedVector<Element, const MINIMUM_ITEMS: usize, const MAXIMUM_ITEMS: usize>(Vec<Element>);

impl<Element, const MINIMUM_ITEMS: usize, const MAXIMUM_ITEMS: usize>
    BoundedVector<Element, MINIMUM_ITEMS, MAXIMUM_ITEMS>
{
    pub fn new(elements: Vec<Element>) -> Result<Self, ProtocolError> {
        ProtocolError::invalid_unless(
            (MINIMUM_ITEMS..=MAXIMUM_ITEMS).contains(&elements.len()),
            "list length outside its limits",
        )?;
        Ok(Self(elements))
    }
}

impl<Element, const MINIMUM_ITEMS: usize, const MAXIMUM_ITEMS: usize> TryFrom<Vec<Element>>
    for BoundedVector<Element, MINIMUM_ITEMS, MAXIMUM_ITEMS>
{
    type Error = ProtocolError;

    fn try_from(elements: Vec<Element>) -> Result<Self, Self::Error> {
        Self::new(elements)
    }
}

impl<Element, const MINIMUM_ITEMS: usize, const MAXIMUM_ITEMS: usize> Deref
    for BoundedVector<Element, MINIMUM_ITEMS, MAXIMUM_ITEMS>
{
    type Target = [Element];

    fn deref(&self) -> &[Element] {
        &self.0
    }
}

#[cfg(test)]
mod tests {
    use super::BoundedVector;

    #[test]
    fn rejects_a_list_below_the_minimum_and_above_the_maximum() {
        assert!(BoundedVector::<u8, 1, 2>::new(vec![]).is_err());
        assert!(BoundedVector::<u8, 1, 2>::new(vec![1, 2, 3]).is_err());
    }

    #[test]
    fn accepts_a_list_at_each_limit() {
        assert_eq!(BoundedVector::<u8, 1, 2>::new(vec![1]).map(|list| list.len()), Ok(1));
        assert_eq!(BoundedVector::<u8, 1, 2>::new(vec![1, 2]).map(|list| list.len()), Ok(2));
    }
}
