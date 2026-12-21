use serde::{Deserialize, Serialize};

use crate::StartupMark;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(rename_all = "camelCase")]
pub struct StartupTraceEntry {
    mark: StartupMark,
    monotonic_nanoseconds: u64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    violated_directive: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    blocked_resource: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    revealed_by: Option<String>,
}

#[cfg(test)]
impl StartupTraceEntry {
    pub fn mark(&self) -> StartupMark {
        self.mark
    }

    pub fn monotonic_nanoseconds(&self) -> u64 {
        self.monotonic_nanoseconds
    }
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::StartupTraceEntry;
    use crate::StartupMark;

    #[test]
    fn a_plain_mark_is_one_json_object_with_two_keys() {
        let entry = StartupTraceEntry::builder()
            .mark(StartupMark::WindowCreated)
            .monotonic_nanoseconds(1_234)
            .build();

        assert_eq!(
            serde_json::to_value(&entry).unwrap(),
            json!({"mark": "windowCreated", "monotonicNanoseconds": 1234})
        );
    }

    #[test]
    fn a_violation_carries_its_directive_and_blocked_resource() {
        let entry = StartupTraceEntry::builder()
            .mark(StartupMark::ContentSecurityPolicyViolation)
            .monotonic_nanoseconds(9)
            .violated_directive("style-src-attr".to_owned())
            .blocked_resource("inline".to_owned())
            .build();

        assert_eq!(
            serde_json::to_value(&entry).unwrap(),
            json!({
                "mark": "contentSecurityPolicyViolation",
                "monotonicNanoseconds": 9,
                "violatedDirective": "style-src-attr",
                "blockedResource": "inline"
            })
        );
    }

    #[test]
    fn a_window_shown_entry_names_what_revealed_the_window() {
        let entry = StartupTraceEntry::builder()
            .mark(StartupMark::WindowShown)
            .monotonic_nanoseconds(5)
            .revealed_by("fallbackTimer".to_owned())
            .build();

        assert_eq!(
            serde_json::to_value(&entry).unwrap(),
            json!({"mark": "windowShown", "monotonicNanoseconds": 5, "revealedBy": "fallbackTimer"})
        );
    }
}
