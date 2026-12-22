use std::net::SocketAddrV4;
use std::sync::Arc;

use tokio::io::AsyncWriteExt;
use tokio::net::TcpStream;
use tokio::time::timeout;
use wdt_crypto::StaticKeyPair;
use wdt_protocol::{DeviceHello, ProtocolTimeouts};

use crate::{
    AbortableSink, AddressCheck, ConnectionIntent, ConnectionLimits, ExpectedPeer, FrameReader, InitiatorHandshake,
    LocalTrustView, SessionConnection, SessionError, TcpSocketOptions,
};

#[derive(bon::Builder)]
pub struct SessionConnector {
    static_key_pair: Arc<StaticKeyPair>,
    local_device_hello: DeviceHello,
    trust_view: Arc<dyn LocalTrustView>,
    connection_limits: Arc<ConnectionLimits>,
    destination_address_check: AddressCheck,
}

impl SessionConnector {
    pub async fn connect(
        &self,
        destination: SocketAddrV4,
        expected_peer: ExpectedPeer,
        connection_intent: ConnectionIntent,
    ) -> Result<SessionConnection, SessionError> {
        if !(self.destination_address_check)(*destination.ip()) {
            return Err(SessionError::AddressNotLocal);
        }
        let stream = timeout(ProtocolTimeouts::CONNECT_ATTEMPT, TcpStream::connect(destination))
            .await
            .map_err(|_| std::io::Error::from(std::io::ErrorKind::TimedOut))??;
        TcpSocketOptions::configure_session_socket(&stream)?;
        let (read_half, mut write_half) = stream.into_split();
        let mut frames = FrameReader::new(read_half);
        let handshake = InitiatorHandshake::builder()
            .static_key_pair(&self.static_key_pair)
            .expected_peer(expected_peer)
            .connection_intent(connection_intent)
            .local_device_hello(self.local_device_hello.clone())
            .trust_view(Arc::clone(&self.trust_view))
            .build();
        match handshake.run(&mut frames, &mut write_half).await {
            Ok(established) => Ok(SessionConnection::start(
                established,
                frames,
                write_half,
                &self.trust_view,
                &self.connection_limits,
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
