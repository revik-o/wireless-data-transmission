use std::net::SocketAddrV4;
use std::sync::Arc;

use tokio::io::AsyncWriteExt;
use tokio::net::TcpStream;
use tokio::time::timeout;
use wdt_eventstream::EventStream;
use wdt_protocol::{DeviceHello, ProtocolTimeouts};

use crate::tcp_sink::TcpSink;
use crate::{
    AbortableSink, ConnectionIntent, ExpectedPeer, FrameReader, InitiatorHandshake, InterfaceSource, LocalAddressGate,
    SessionClosedTrace, SessionConnection, SessionContext, SessionError, SessionPhase, SessionPhaseTracker,
    TcpSocketOptions, TrustObservation,
};

#[derive(bon::Builder)]
pub struct SessionConnector {
    local_device_hello: DeviceHello,
    context: SessionContext,
    interface_source: Arc<dyn InterfaceSource>,
    #[cfg(test)]
    #[builder(default)]
    allows_loopback: bool,
}

impl SessionConnector {
    #[cfg(not(test))]
    fn address_gate(&self) -> LocalAddressGate {
        LocalAddressGate::new(self.interface_source.subscribe())
    }

    #[cfg(test)]
    fn address_gate(&self) -> LocalAddressGate {
        LocalAddressGate::new(self.interface_source.subscribe(), self.allows_loopback)
    }

    pub fn event_stream(&self) -> &EventStream {
        self.context.event_stream()
    }

    pub async fn connect(
        &self,
        destination: SocketAddrV4,
        expected_peer: ExpectedPeer,
        connection_intent: ConnectionIntent,
    ) -> Result<SessionConnection, SessionError> {
        if !self.address_gate().admits(*destination.ip()) {
            return Err(SessionError::AddressNotLocal);
        }
        let phase_tracker = Arc::new(self.context.new_phase_tracker());
        let trace_intent = connection_intent.clone();
        let outcome = self
            .connect_and_handshake(destination, expected_peer, connection_intent, &phase_tracker)
            .await;
        match outcome {
            Ok(connection) => Ok(connection),
            Err(error) => {
                self.context
                    .event_stream()
                    .publish(SessionClosedTrace::of_failed_connection(&error, Some(&trace_intent)));
                phase_tracker.advance_to(SessionPhase::Closed);
                Err(error)
            }
        }
    }

    async fn connect_and_handshake(
        &self,
        destination: SocketAddrV4,
        expected_peer: ExpectedPeer,
        connection_intent: ConnectionIntent,
        phase_tracker: &Arc<SessionPhaseTracker>,
    ) -> Result<SessionConnection, SessionError> {
        let trust_observation = TrustObservation::starting_now(&**self.context.trust_view(), expected_peer);
        let stream = timeout(ProtocolTimeouts::CONNECT_ATTEMPT, TcpStream::connect(destination))
            .await
            .map_err(|_| std::io::Error::from(std::io::ErrorKind::TimedOut))??;
        TcpSocketOptions::configure_session_socket(&stream)?;
        phase_tracker.advance_to(SessionPhase::Handshaking);
        let (read_half, write_half) = stream.into_split();
        let mut sink = TcpSink::builder().half(Some(write_half)).build();
        let mut frames = FrameReader::new(read_half);
        let handshake = InitiatorHandshake::builder()
            .expected_peer(expected_peer)
            .connection_intent(connection_intent)
            .local_device_hello(self.local_device_hello.clone())
            .trust_view(Arc::clone(self.context.trust_view()))
            .trust_observation(trust_observation)
            .handshake_timeouts(self.context.handshake_timeouts())
            .build();
        match handshake.run(&mut frames, &mut sink).await {
            Ok(established) => Ok(SessionConnection::start(
                established,
                frames,
                sink,
                &self.context,
                Arc::clone(phase_tracker),
            )),
            Err(error) => {
                if error.is_closed_gracefully() {
                    let _ = sink.shutdown().await;
                } else {
                    sink.abort();
                }
                Err(error)
            }
        }
    }
}
