use serde::{Deserialize, Serialize};
use specta::Type;

use crate::DiagnosticText;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, Type)]
#[serde(rename_all = "camelCase")]
pub struct FrontendStartupFailureReport {
    error_message: DiagnosticText,
}

impl FrontendStartupFailureReport {
    pub fn new(error_message: DiagnosticText) -> Self {
        Self { error_message }
    }

    pub fn error_message(&self) -> &DiagnosticText {
        &self.error_message
    }
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::FrontendStartupFailureReport;
    use crate::DiagnosticText;

    #[test]
    fn serializes_the_message_in_camel_case() {
        let report = FrontendStartupFailureReport::new(DiagnosticText::new("bootstrap failed"));

        assert_eq!(
            serde_json::to_value(&report).unwrap(),
            json!({"errorMessage": "bootstrap failed"})
        );
    }

    #[test]
    fn a_message_with_a_newline_a_nul_and_a_huge_tail_arrives_cleaned_and_bounded() {
        let untrusted = format!("boom\nforged log line\0{}", "x".repeat(4_000));

        let report: FrontendStartupFailureReport = serde_json::from_value(json!({"errorMessage": untrusted})).unwrap();

        assert!(
            report
                .error_message()
                .as_text()
                .starts_with("boom\u{FFFD}forged log line\u{FFFD}")
        );
        assert_eq!(report.error_message().as_text().len(), DiagnosticText::MAXIMUM_BYTES);
    }
}
