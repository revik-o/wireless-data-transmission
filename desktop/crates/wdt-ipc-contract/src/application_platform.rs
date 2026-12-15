use serde::{Deserialize, Serialize};
use specta::Type;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize, Type)]
#[serde(rename_all = "camelCase")]
pub enum ApplicationPlatform {
    Windows,
    Linux,
}

#[cfg(test)]
mod tests {
    use super::ApplicationPlatform;

    #[test]
    fn serializes_as_a_lowercase_word() {
        assert_eq!(
            serde_json::to_string(&ApplicationPlatform::Windows).unwrap(),
            "\"windows\""
        );
        assert_eq!(serde_json::to_string(&ApplicationPlatform::Linux).unwrap(), "\"linux\"");
    }
}
