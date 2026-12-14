#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SessionPhase {
    Connecting,
    Handshaking,
    Established,
    Closed,
}

impl SessionPhase {
    pub fn is_terminal(self) -> bool {
        self == Self::Closed
    }
}

#[cfg(test)]
mod tests {
    use super::SessionPhase;

    #[test]
    fn only_closed_is_terminal() {
        assert!(SessionPhase::Closed.is_terminal());
        assert!(!SessionPhase::Connecting.is_terminal());
        assert!(!SessionPhase::Handshaking.is_terminal());
        assert!(!SessionPhase::Established.is_terminal());
    }
}
