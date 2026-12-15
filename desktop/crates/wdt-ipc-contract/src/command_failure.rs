use serde::{Deserialize, Serialize};
use specta::Type;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, Type)]
#[serde(rename_all = "camelCase")]
pub struct CommandFailure {
    error_code: String,
    detail: String,
}

impl CommandFailure {
    pub fn new(error_code: String, detail: String) -> Self {
        Self { error_code, detail }
    }

    pub fn error_code(&self) -> &str {
        &self.error_code
    }

    pub fn detail(&self) -> &str {
        &self.detail
    }
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::CommandFailure;

    #[test]
    fn serializes_code_and_detail_in_camel_case() {
        let failure = CommandFailure::new("channelClosed".to_owned(), "the window went away".to_owned());

        assert_eq!(
            serde_json::to_value(&failure).unwrap(),
            json!({"errorCode": "channelClosed", "detail": "the window went away"})
        );
    }
}
