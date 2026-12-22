use std::time::Duration;

use wdt_protocol::ProtocolTimeouts;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SessionActivity {
    Idle,
    Transferring,
}

impl SessionActivity {
    pub fn ping_interval(self) -> Duration {
        match self {
            Self::Idle => ProtocolTimeouts::PING_INTERVAL_WHEN_IDLE,
            Self::Transferring => ProtocolTimeouts::PING_INTERVAL_DURING_TRANSFER,
        }
    }

    pub fn silence_timeout(self) -> Duration {
        match self {
            Self::Idle => ProtocolTimeouts::SILENCE_WHEN_IDLE,
            Self::Transferring => ProtocolTimeouts::SILENCE_DURING_TRANSFER,
        }
    }
}
