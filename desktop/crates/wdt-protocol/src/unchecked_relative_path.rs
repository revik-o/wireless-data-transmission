use std::fmt::{self, Debug, Formatter};

use serde::{Deserialize, Serialize};

use crate::{PathComponent, ProtocolLimits};

#[derive(Clone, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(transparent)]
pub struct UncheckedRelativePath(String);

impl UncheckedRelativePath {
    pub fn new(text: String) -> Self {
        Self(text)
    }

    pub fn path_components(&self) -> Option<Vec<PathComponent>> {
        if self.0.len() > ProtocolLimits::MAXIMUM_PATH_BYTES {
            return None;
        }
        let components = self
            .0
            .split('/')
            .map(|component| PathComponent::new(component.to_owned()).ok())
            .collect::<Option<Vec<_>>>()?;
        (components.len() <= ProtocolLimits::MAXIMUM_PATH_COMPONENTS).then_some(components)
    }

    pub fn unchecked_text_for_display(&self) -> &str {
        &self.0
    }
}

impl Debug for UncheckedRelativePath {
    fn fmt(&self, formatter: &mut Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("UncheckedRelativePath")
            .field("length", &self.0.len())
            .finish_non_exhaustive()
    }
}

#[cfg(test)]
mod tests {
    use super::UncheckedRelativePath;

    #[test]
    fn hands_out_the_text_for_display_as_received() {
        let path = UncheckedRelativePath::new(" a ".to_owned());

        assert_eq!(path.unchecked_text_for_display(), " a ");
    }
}
