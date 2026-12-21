use zbus::OwnedObjectPath;

use crate::call_state::CallState;

#[derive(Debug, Clone, PartialEq, Eq, bon::Builder)]
pub struct CallSnapshot {
    pub path: OwnedObjectPath,
    pub state: CallState,
    pub line_identification: String,
    pub name: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum TelephonyEvent {
    ServiceAppeared,
    ServiceGone,
    AudioGatewayAdded {
        path: OwnedObjectPath,
    },
    AudioGatewayRemoved {
        path: OwnedObjectPath,
    },
    CallAdded {
        call: CallSnapshot,
    },
    CallStateChanged {
        path: OwnedObjectPath,
        state: CallState,
    },
    CallRemoved {
        path: OwnedObjectPath,
    },
    WatcherFailed {
        reason: String,
    },
}
