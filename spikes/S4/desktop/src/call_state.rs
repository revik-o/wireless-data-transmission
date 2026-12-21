#[derive(Debug, Clone, PartialEq, Eq)]
pub enum CallState {
    Active,
    Held,
    Dialing,
    Alerting,
    Incoming,
    Waiting,
    Disconnected,
    Unrecognized(String),
}

impl CallState {
    pub fn from_wire(text: &str) -> Self {
        match text {
            "active" => Self::Active,
            "held" => Self::Held,
            "dialing" => Self::Dialing,
            "alerting" => Self::Alerting,
            "incoming" => Self::Incoming,
            "waiting" => Self::Waiting,
            "disconnected" => Self::Disconnected,
            other => Self::Unrecognized(other.to_owned()),
        }
    }

    pub fn to_wire(&self) -> &str {
        match self {
            Self::Active => "active",
            Self::Held => "held",
            Self::Dialing => "dialing",
            Self::Alerting => "alerting",
            Self::Incoming => "incoming",
            Self::Waiting => "waiting",
            Self::Disconnected => "disconnected",
            Self::Unrecognized(text) => text,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::CallState;

    #[test]
    fn every_documented_state_round_trips_through_its_wire_text() {
        for text in [
            "active",
            "held",
            "dialing",
            "alerting",
            "incoming",
            "waiting",
            "disconnected",
        ] {
            assert_eq!(CallState::from_wire(text).to_wire(), text);
        }
    }

    #[test]
    fn keeps_an_undocumented_state_instead_of_dropping_the_text() {
        let state = CallState::from_wire("response_and_hold");
        assert_eq!(
            state,
            CallState::Unrecognized("response_and_hold".to_owned())
        );
        assert_eq!(state.to_wire(), "response_and_hold");
    }
}
