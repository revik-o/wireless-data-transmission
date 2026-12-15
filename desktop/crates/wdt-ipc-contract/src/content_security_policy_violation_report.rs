use serde::{Deserialize, Serialize};
use specta::Type;

use crate::DiagnosticText;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, Type)]
#[serde(rename_all = "camelCase")]
pub struct ContentSecurityPolicyViolationReport {
    violated_directive: DiagnosticText,
    blocked_resource: DiagnosticText,
}

impl ContentSecurityPolicyViolationReport {
    pub fn new(violated_directive: DiagnosticText, blocked_resource: DiagnosticText) -> Self {
        Self {
            violated_directive,
            blocked_resource,
        }
    }

    pub fn violated_directive(&self) -> &DiagnosticText {
        &self.violated_directive
    }

    pub fn blocked_resource(&self) -> &DiagnosticText {
        &self.blocked_resource
    }
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::ContentSecurityPolicyViolationReport;

    #[test]
    fn deserializes_the_fields_of_a_securitypolicyviolation_event() {
        let report: ContentSecurityPolicyViolationReport =
            serde_json::from_value(json!({"violatedDirective": "style-src-attr", "blockedResource": "inline"}))
                .unwrap();

        assert_eq!(report.violated_directive().as_text(), "style-src-attr");
        assert_eq!(report.blocked_resource().as_text(), "inline");
    }

    #[test]
    fn both_fields_are_cleaned_when_the_report_is_deserialized() {
        let report: ContentSecurityPolicyViolationReport = serde_json::from_value(
            json!({"violatedDirective": "style-src\nforged line", "blockedResource": "a\u{0}b"}),
        )
        .unwrap();

        assert_eq!(report.violated_directive().as_text(), "style-src\u{FFFD}forged line");
        assert_eq!(report.blocked_resource().as_text(), "a\u{FFFD}b");
    }
}
