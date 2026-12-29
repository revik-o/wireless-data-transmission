use std::sync::Arc;

use wdt_eventstream::EventStream;

use crate::{
    ConnectionLimits, HandshakeTimeouts, LocalTrustView, PairingAdmission, SessionPhaseTracker, SessionRegistry,
};

#[derive(Clone, bon::Builder)]
pub struct SessionContext {
    trust_view: Arc<dyn LocalTrustView>,
    pairing_admission: Arc<dyn PairingAdmission>,
    #[builder(default)]
    handshake_timeouts: HandshakeTimeouts,
    #[builder(default)]
    connection_limits: Arc<ConnectionLimits>,
    #[builder(default)]
    session_registry: Arc<SessionRegistry>,
    #[builder(default)]
    event_stream: EventStream,
}

impl SessionContext {
    pub fn trust_view(&self) -> &Arc<dyn LocalTrustView> {
        &self.trust_view
    }

    pub fn pairing_admission(&self) -> &Arc<dyn PairingAdmission> {
        &self.pairing_admission
    }

    pub(crate) fn handshake_timeouts(&self) -> HandshakeTimeouts {
        self.handshake_timeouts
    }

    pub fn connection_limits(&self) -> &Arc<ConnectionLimits> {
        &self.connection_limits
    }

    pub fn session_registry(&self) -> &Arc<SessionRegistry> {
        &self.session_registry
    }

    pub fn event_stream(&self) -> &EventStream {
        &self.event_stream
    }

    pub fn new_phase_tracker(&self) -> SessionPhaseTracker {
        SessionPhaseTracker::new(self.event_stream.clone())
    }
}
