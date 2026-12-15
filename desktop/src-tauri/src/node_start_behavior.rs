use std::time::Duration;

#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub enum NodeStartBehavior {
    #[default]
    Immediate,
    DelayedBy(Duration),
    FailsWith(String),
}

impl NodeStartBehavior {
    pub const DELAY_PREFIX: &'static str = "delay:";
    pub const FAILURE_PREFIX: &'static str = "fail:";

    pub fn parse(text: &str) -> Option<Self> {
        if let Some(milliseconds) = text.strip_prefix(Self::DELAY_PREFIX) {
            return milliseconds
                .parse::<u64>()
                .ok()
                .map(|parsed| Self::DelayedBy(Duration::from_millis(parsed)));
        }
        text.strip_prefix(Self::FAILURE_PREFIX)
            .filter(|error_code| !error_code.is_empty())
            .map(|error_code| Self::FailsWith(error_code.to_owned()))
    }
}

#[cfg(test)]
mod tests {
    use std::time::Duration;

    use super::NodeStartBehavior;

    #[test]
    fn parses_a_delay_in_milliseconds() {
        assert_eq!(
            NodeStartBehavior::parse("delay:1500"),
            Some(NodeStartBehavior::DelayedBy(Duration::from_millis(1500)))
        );
    }

    #[test]
    fn parses_a_failure_with_its_code() {
        assert_eq!(
            NodeStartBehavior::parse("fail:nodeStartFailed"),
            Some(NodeStartBehavior::FailsWith("nodeStartFailed".to_owned()))
        );
    }

    #[test]
    fn rejects_unknown_text_a_bad_number_and_an_empty_code() {
        assert_eq!(NodeStartBehavior::parse("slow"), None);
        assert_eq!(NodeStartBehavior::parse("delay:soon"), None);
        assert_eq!(NodeStartBehavior::parse("fail:"), None);
    }
}
