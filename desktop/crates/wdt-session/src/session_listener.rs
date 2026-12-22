use std::net::SocketAddrV4;
use std::sync::Arc;
use std::time::Duration;

use socket2::SockRef;
use tokio::io::AsyncWriteExt;
use tokio::net::{TcpListener, TcpStream};
use tokio::sync::{mpsc, watch};
use tokio_stream::wrappers::ReceiverStream;
use wdt_crypto::StaticKeyPair;
use wdt_protocol::DeviceHello;

use crate::{
    AbortableSink, AddressCheck, ConnectionLimits, FrameReader, GracefulClose, LocalTrustView, ResponderHandshake,
    SessionConnection, TcpSocketOptions,
};

const ACCEPT_FAILURE_PAUSE: Duration = Duration::from_millis(100);
const BIND_RETRY_PAUSE: Duration = Duration::from_secs(1);
const ESTABLISHED_QUEUE_CAPACITY: usize = 16;

#[derive(bon::Builder)]
pub struct SessionListener {
    bind_address: SocketAddrV4,
    static_key_pair: Arc<StaticKeyPair>,
    local_device_hello: DeviceHello,
    trust_view: Arc<dyn LocalTrustView>,
    connection_limits: Arc<ConnectionLimits>,
    source_address_check: AddressCheck,
}

pub struct RunningSessionListener {
    listening_address: watch::Receiver<Option<SocketAddrV4>>,
    connections: ReceiverStream<SessionConnection>,
}

impl RunningSessionListener {
    pub fn listening_address(&self) -> watch::Receiver<Option<SocketAddrV4>> {
        self.listening_address.clone()
    }

    pub fn subscribe(self) -> ReceiverStream<SessionConnection> {
        self.connections
    }
}

enum ListeningOutcome {
    Stopped,
    Closed,
}

impl SessionListener {
    pub fn start(self) -> RunningSessionListener {
        let (connection_sender, connection_receiver) = mpsc::channel(ESTABLISHED_QUEUE_CAPACITY);
        let (address_sender, address_receiver) = watch::channel(None);
        tokio::spawn(Arc::new(self).keep_listening_while_allowed(connection_sender, address_sender));
        RunningSessionListener {
            listening_address: address_receiver,
            connections: ReceiverStream::new(connection_receiver),
        }
    }

    async fn keep_listening_while_allowed(
        self: Arc<Self>,
        established: mpsc::Sender<SessionConnection>,
        listening_address: watch::Sender<Option<SocketAddrV4>>,
    ) {
        let mut allowed = self.trust_view.subscribe_listening_allowed();
        let mut port = self.bind_address.port();
        loop {
            if *allowed.borrow_and_update() {
                match self
                    .listen_until_closed(&mut allowed, &mut port, &established, &listening_address)
                    .await
                {
                    ListeningOutcome::Stopped => return,
                    ListeningOutcome::Closed => {}
                }
            } else {
                listening_address.send_replace(None);
                tokio::select! {
                    () = established.closed() => return,
                    changed = allowed.changed() => {
                        if changed.is_err() {
                            return;
                        }
                    }
                }
            }
        }
    }

    async fn listen_until_closed(
        self: &Arc<Self>,
        allowed: &mut watch::Receiver<bool>,
        port: &mut u16,
        established: &mpsc::Sender<SessionConnection>,
        listening_address: &watch::Sender<Option<SocketAddrV4>>,
    ) -> ListeningOutcome {
        let bound = TcpListener::bind(SocketAddrV4::new(*self.bind_address.ip(), *port)).await;
        let Some((tcp_listener, bound_address)) = bound.ok().and_then(|tcp_listener| {
            let bound_address = SockRef::from(&tcp_listener).local_addr().ok()?.as_socket_ipv4()?;
            Some((tcp_listener, bound_address))
        }) else {
            tokio::time::sleep(BIND_RETRY_PAUSE).await;
            return ListeningOutcome::Closed;
        };
        *port = bound_address.port();
        listening_address.send_replace(Some(bound_address));
        loop {
            tokio::select! {
                () = established.closed() => return ListeningOutcome::Stopped,
                changed = allowed.changed() => {
                    if changed.is_err() {
                        return ListeningOutcome::Stopped;
                    }
                    if !*allowed.borrow_and_update() {
                        return ListeningOutcome::Closed;
                    }
                }
                accepted = tcp_listener.accept() => match accepted {
                    Ok((stream, _)) => Arc::clone(self).serve(stream, established.clone()),
                    Err(_) => tokio::time::sleep(ACCEPT_FAILURE_PAUSE).await,
                },
            }
        }
    }

    fn serve(self: Arc<Self>, stream: TcpStream, established: mpsc::Sender<SessionConnection>) {
        let source_address = SockRef::from(&stream)
            .peer_addr()
            .ok()
            .and_then(|source| source.as_socket_ipv4())
            .map(|source| *source.ip());
        let Some(source_address) = source_address else {
            let _ = stream.set_zero_linger();
            return;
        };
        if !(self.source_address_check)(source_address) {
            let _ = stream.set_zero_linger();
            return;
        }
        let permit = self.connection_limits.admit_connection(source_address);
        let Ok(permit) = permit else {
            let _ = stream.set_zero_linger();
            return;
        };
        if TcpSocketOptions::configure_session_socket(&stream).is_err() {
            let _ = stream.set_zero_linger();
            return;
        }
        tokio::spawn(async move {
            let (read_half, mut write_half) = stream.into_split();
            let mut frames = FrameReader::new(read_half);
            let handshake = ResponderHandshake::builder()
                .static_key_pair(&self.static_key_pair)
                .local_device_hello(self.local_device_hello.clone())
                .trust_view(Arc::clone(&self.trust_view))
                .connection_limits(Arc::clone(&self.connection_limits))
                .build();
            let outcome = handshake.run(&mut frames, &mut write_half).await;
            match outcome {
                Ok(handshake) => {
                    drop(permit);
                    let connection = SessionConnection::start(
                        handshake,
                        frames,
                        write_half,
                        &self.trust_view,
                        &self.connection_limits,
                    );
                    let _ = established.send(connection).await;
                }
                Err(error) if error.is_closed_gracefully() => {
                    let _ = write_half.shutdown().await;
                    GracefulClose::drain_until_peer_closes(frames.source_mut()).await;
                }
                Err(_) => write_half.abort(),
            }
        });
    }
}
