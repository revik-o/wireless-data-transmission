use std::net::SocketAddrV4;
use std::sync::Arc;

use tokio::io::AsyncWriteExt;
use tokio::net::TcpStream;
use tokio::time::timeout;
use wdt_crypto::StaticKeyPair;
use wdt_eventstream::EventStream;
use wdt_protocol::{DeviceHello, ProtocolTimeouts};

use crate::{
    AbortableSink, AddressCheck, ConnectionIntent, ExpectedPeer, FrameReader, InitiatorHandshake, SessionClosedTrace,
    SessionConnection, SessionContext, SessionError, SessionPhase, SessionPhaseTracker, TcpSocketOptions,
};

#[derive(bon::Builder)]
pub struct SessionConnector {
    static_key_pair: Arc<StaticKeyPair>,
    local_device_hello: DeviceHello,
    context: SessionContext,
    destination_address_check: AddressCheck,
}

impl SessionConnector {
    pub fn event_stream(&self) -> &EventStream {
        self.context.event_stream()
    }

    pub async fn connect(
        &self,
        destination: SocketAddrV4,
        expected_peer: ExpectedPeer,
        connection_intent: ConnectionIntent,
    ) -> Result<SessionConnection, SessionError> {
        if !(self.destination_address_check)(*destination.ip()) {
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
        let stream = timeout(ProtocolTimeouts::CONNECT_ATTEMPT, TcpStream::connect(destination))
            .await
            .map_err(|_| std::io::Error::from(std::io::ErrorKind::TimedOut))??;
        TcpSocketOptions::configure_session_socket(&stream)?;
        phase_tracker.advance_to(SessionPhase::Handshaking);
        let (read_half, mut write_half) = stream.into_split();
        let mut frames = FrameReader::new(read_half);
        let handshake = InitiatorHandshake::builder()
            .static_key_pair(&self.static_key_pair)
            .expected_peer(expected_peer)
            .connection_intent(connection_intent)
            .local_device_hello(self.local_device_hello.clone())
            .trust_view(Arc::clone(self.context.trust_view()))
            .build();
        match handshake.run(&mut frames, &mut write_half).await {
            Ok(established) => Ok(SessionConnection::start(
                established,
                frames,
                write_half,
                &self.context,
                Arc::clone(phase_tracker),
            )),
            Err(error) => {
                if error.is_closed_gracefully() {
                    let _ = write_half.shutdown().await;
                } else {
                    write_half.abort();
                }
                Err(error)
            }
        }
    }
}
