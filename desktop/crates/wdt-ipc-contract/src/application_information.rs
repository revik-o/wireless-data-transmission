use serde::{Deserialize, Serialize};
use specta::Type;

use crate::ApplicationPlatform;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, Type)]
#[serde(rename_all = "camelCase")]
pub struct ApplicationInformation {
    version: String,
    platform: ApplicationPlatform,
}

impl ApplicationInformation {
    pub fn new(version: String, platform: ApplicationPlatform) -> Self {
        Self { version, platform }
    }

    pub fn version(&self) -> &str {
        &self.version
    }

    pub fn platform(&self) -> ApplicationPlatform {
        self.platform
    }
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::ApplicationInformation;
    use crate::ApplicationPlatform;

    #[test]
    fn serializes_version_and_platform_in_camel_case() {
        let information = ApplicationInformation::new("2.0.0".to_owned(), ApplicationPlatform::Linux);

        let encoded = serde_json::to_value(&information).unwrap();

        assert_eq!(encoded, json!({"version": "2.0.0", "platform": "linux"}));
        assert_eq!(information.version(), "2.0.0");
        assert_eq!(information.platform(), ApplicationPlatform::Linux);
    }
}
