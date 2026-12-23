use crate::TransportFailure;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SessionCloseReason {
    Refused,
    Transport(TransportFailure),
}

impl SessionCloseReason {
    pub fn wire_name(self) -> &'static str {
        match self {
            Self::Refused => "refused",
            Self::Transport(failure) => failure.wire_name(),
        }
    }
}
