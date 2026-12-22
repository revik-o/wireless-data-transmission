use serde::{Deserialize, Serialize};

use crate::{Capability, ProtocolError, ProtocolLimits};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(try_from = "Vec<String>")]
pub struct CapabilityList(Vec<Capability>);

impl CapabilityList {
    pub fn new(capabilities: Vec<Capability>) -> Self {
        let mut distinct = Vec::with_capacity(capabilities.len());
        for capability in capabilities {
            if !distinct.contains(&capability) {
                distinct.push(capability);
            }
        }
        Self(distinct)
    }

    pub fn as_slice(&self) -> &[Capability] {
        &self.0
    }
}

impl TryFrom<Vec<String>> for CapabilityList {
    type Error = ProtocolError;

    fn try_from(names: Vec<String>) -> Result<Self, Self::Error> {
        ProtocolError::invalid_unless(
            names.len() <= ProtocolLimits::MAXIMUM_CAPABILITIES && names.iter().all(|name| is_capability_name(name)),
            "capability list breaks its limits",
        )?;
        let known = names
            .iter()
            .filter_map(|name| serde_json::from_value(serde_json::Value::String(name.clone())).ok())
            .collect();
        Ok(Self::new(known))
    }
}

fn is_capability_name(name: &str) -> bool {
    let mut characters = name.chars();
    characters.next().is_some_and(|first| first.is_ascii_lowercase())
        && characters.all(|character| character.is_ascii_alphanumeric())
        && name.chars().count() <= ProtocolLimits::MAXIMUM_CAPABILITY_CHARACTERS
}

#[cfg(test)]
mod tests {
    use super::CapabilityList;
    use crate::Capability;

    fn parse(names: &[&str]) -> Result<CapabilityList, crate::ProtocolError> {
        CapabilityList::try_from(names.iter().map(|name| (*name).to_owned()).collect::<Vec<_>>())
    }

    #[test]
    fn drops_unknown_and_repeated_capabilities() {
        let capabilities = parse(&["transfer", "holograms", "clipboard", "transfer"]).unwrap();

        assert_eq!(capabilities.as_slice(), [Capability::Transfer, Capability::Clipboard]);
    }

    #[test]
    fn rejects_names_that_break_the_pattern_or_the_length() {
        assert!(parse(&["Transfer"]).is_err());
        assert!(parse(&[""]).is_err());
        assert!(parse(&[&"a".repeat(65)]).is_err());
    }

    #[test]
    fn rejects_more_than_thirty_two_names_before_dropping_unknown_ones() {
        let names: Vec<String> = (0..33).map(|number| format!("capability{number}")).collect();

        assert!(CapabilityList::try_from(names).is_err());
    }
}
