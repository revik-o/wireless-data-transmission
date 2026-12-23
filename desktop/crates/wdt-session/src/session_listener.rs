use std::collections::HashMap;
use std::net::{Ipv4Addr, SocketAddrV4};
use std::sync::Arc;
use std::time::Duration;

use socket2::SockRef;
use tokio::io::AsyncWriteExt;
use tokio::net::{TcpListener, TcpStream};
use tokio::sync::{mpsc, watch};
use tokio::task::{AbortHandle, JoinSet};
use tokio_stream::wrappers::ReceiverStream;
use wdt_protocol::DeviceHello;

use crate::{
    AbortableSink, FrameReader, GracefulClose, InterfaceSource, ListenerAddressSelection, ListeningSocket,
    LocalAddressGate, NetworkInterface, ResponderHandshake, SessionClosedTrace, SessionConnection, SessionContext,
    SessionPhase, TcpSocketOptions,
};

const ACCEPT_FAILURE_PAUSE: Duration = Duration::from_millis(100);
const BIND_RETRY_PAUSE: Duration = Duration::from_secs(1);
const ESTABLISHED_QUEUE_CAPACITY: usize = 16;

#[derive(bon::Builder)]
pub struct SessionListener {
    announced_port: u16,
    local_device_hello: DeviceHello,
    context: SessionContext,
    interface_source: Arc<dyn InterfaceSource>,
    #[cfg(test)]
    #[builder(default)]
    binds_loopback: bool,
}

pub struct RunningSessionListener {
    listening_addresses: watch::Receiver<Vec<SocketAddrV4>>,
    connections: ReceiverStream<SessionConnection>,
}

impl RunningSessionListener {
    pub fn listening_addresses(&self) -> watch::Receiver<Vec<SocketAddrV4>> {
        self.listening_addresses.clone()
    }

    pub fn subscribe(self) -> ReceiverStream<SessionConnection> {
        self.connections
    }
}

enum ListeningChange {
    Stopped,
    Rebind,
}

impl SessionListener {
    pub fn start(self) -> RunningSessionListener {
        let (connection_sender, connection_receiver) = mpsc::channel(ESTABLISHED_QUEUE_CAPACITY);
        let (address_sender, address_receiver) = watch::channel(Vec::new());
        tokio::spawn(Arc::new(self).keep_listening(connection_sender, address_sender));
        RunningSessionListener {
            listening_addresses: address_receiver,
            connections: ReceiverStream::new(connection_receiver),
        }
    }

    #[cfg(not(test))]
    fn address_gate(&self) -> LocalAddressGate {
        LocalAddressGate::new(self.interface_source.subscribe())
    }

    #[cfg(test)]
    fn address_gate(&self) -> LocalAddressGate {
        LocalAddressGate::new(self.interface_source.subscribe(), self.binds_loopback)
    }

    async fn keep_listening(
        self: Arc<Self>,
        established: mpsc::Sender<SessionConnection>,
        listening_addresses: watch::Sender<Vec<SocketAddrV4>>,
    ) {
        let mut allowed = self.context.trust_view().subscribe_listening_allowed();
        let mut interfaces = self.interface_source.subscribe();
        let mut port = self.announced_port;
        let desired_addresses =
            |allowed: &mut watch::Receiver<bool>, interfaces: &mut watch::Receiver<Vec<NetworkInterface>>| {
                let is_allowed = *allowed.borrow_and_update();
                let interfaces = interfaces.borrow_and_update();
                let addresses = Self::addresses_to_bind(is_allowed, &interfaces);
                #[cfg(test)]
                let addresses = self.with_test_loopback(addresses, is_allowed, &interfaces);
                addresses
            };
        let mut accepting = JoinSet::new();
        let mut bound: HashMap<Ipv4Addr, (SocketAddrV4, AbortHandle)> = HashMap::new();
        loop {
            let addresses = desired_addresses(&mut allowed, &mut interfaces);
            let before = bound.len();
            bound.retain(|address, (_, accept_loop)| {
                let is_desired = addresses.contains(address);
                if !is_desired {
                    accept_loop.abort();
                }
                is_desired
            });
            for _ in bound.len()..before {
                accepting.join_next().await;
            }
            let missing: Vec<Ipv4Addr> = addresses
                .iter()
                .filter(|address| !bound.contains_key(address))
                .copied()
                .collect();
            for address in missing {
                let Some((tcp_listener, bound_address)) = Self::bind(address, port) else {
                    continue;
                };
                port = bound_address.port();
                let accept_loop =
                    accepting.spawn(Arc::clone(&self).accept_until_stopped(tcp_listener, established.clone()));
                bound.insert(address, (bound_address, accept_loop));
            }
            let published: Vec<SocketAddrV4> = addresses
                .iter()
                .filter_map(|address| bound.get(address).map(|(bound_address, _)| *bound_address))
                .collect();
            listening_addresses.send_if_modified(|current| {
                let is_modified = *current != published;
                *current = published;
                is_modified
            });
            let is_complete = bound.len() == addresses.len();
            if matches!(
                Self::next_change(&established, &mut allowed, &mut interfaces, is_complete).await,
                ListeningChange::Stopped
            ) {
                accepting.shutdown().await;
                listening_addresses.send_replace(Vec::new());
                return;
            }
        }
    }

    async fn next_change(
        established: &mpsc::Sender<SessionConnection>,
        allowed: &mut watch::Receiver<bool>,
        interfaces: &mut watch::Receiver<Vec<NetworkInterface>>,
        is_complete: bool,
    ) -> ListeningChange {
        let retry = async {
            if is_complete {
                std::future::pending::<()>().await;
            }
            tokio::time::sleep(BIND_RETRY_PAUSE).await;
        };
        tokio::select! {
            () = established.closed() => ListeningChange::Stopped,
            changed = allowed.changed() => if changed.is_ok() { ListeningChange::Rebind } else { ListeningChange::Stopped },
            changed = interfaces.changed() => if changed.is_ok() { ListeningChange::Rebind } else { ListeningChange::Stopped },
            () = retry => ListeningChange::Rebind,
        }
    }

    fn addresses_to_bind(is_allowed: bool, interfaces: &[NetworkInterface]) -> Vec<Ipv4Addr> {
        if is_allowed {
            ListenerAddressSelection::select(interfaces)
        } else {
            Vec::new()
        }
    }

    #[cfg(test)]
    fn with_test_loopback(
        &self,
        mut addresses: Vec<Ipv4Addr>,
        is_allowed: bool,
        interfaces: &[NetworkInterface],
    ) -> Vec<Ipv4Addr> {
        let has_loopback = interfaces
            .iter()
            .any(|interface| interface.is_up && interface.address == Ipv4Addr::LOCALHOST);
        if self.binds_loopback && is_allowed && has_loopback {
            addresses.push(Ipv4Addr::LOCALHOST);
        }
        addresses
    }

    fn bind(address: Ipv4Addr, port: u16) -> Option<(TcpListener, SocketAddrV4)> {
        let tcp_listener = ListeningSocket::bind(SocketAddrV4::new(address, port)).ok()?;
        let bound_address = SockRef::from(&tcp_listener).local_addr().ok()?.as_socket_ipv4()?;
        Some((tcp_listener, bound_address))
    }

    async fn accept_until_stopped(
        self: Arc<Self>,
        tcp_listener: TcpListener,
        established: mpsc::Sender<SessionConnection>,
    ) {
        loop {
            match tcp_listener.accept().await {
                Ok((stream, _)) => Arc::clone(&self).serve(stream, established.clone()),
                Err(_) => tokio::time::sleep(ACCEPT_FAILURE_PAUSE).await,
            }
        }
    }

    fn serve(self: Arc<Self>, stream: TcpStream, established: mpsc::Sender<SessionConnection>) {
        let source_address = SockRef::from(&stream)
            .peer_addr()
            .ok()
            .and_then(|source| source.as_socket_ipv4())
            .map(|source| *source.ip());
        let address_gate = self.address_gate();
        let is_admitted = source_address.filter(|source_address| address_gate.admits(*source_address));
        let permit = is_admitted
            .and_then(|source_address| self.context.connection_limits().admit_connection(source_address).ok());
        let Some(permit) = permit.filter(|_| TcpSocketOptions::configure_session_socket(&stream).is_ok()) else {
            let _ = stream.set_zero_linger();
            return;
        };
        tokio::spawn(async move {
            let phase_tracker = Arc::new(self.context.new_phase_tracker());
            phase_tracker.advance_to(SessionPhase::Handshaking);
            let (read_half, mut write_half) = stream.into_split();
            let mut frames = FrameReader::new(read_half);
            let handshake = ResponderHandshake::builder()
                .local_device_hello(self.local_device_hello.clone())
                .trust_view(Arc::clone(self.context.trust_view()))
                .connection_limits(Arc::clone(self.context.connection_limits()))
                .build();
            let outcome = handshake.run(&mut frames, &mut write_half).await;
            match outcome {
                Ok(handshake) => {
                    drop(permit);
                    let connection =
                        SessionConnection::start(handshake, frames, write_half, &self.context, phase_tracker);
                    let _ = established.send(connection).await;
                }
                Err(error) => {
                    self.context
                        .event_stream()
                        .publish(SessionClosedTrace::of_failed_connection(&error, None));
                    phase_tracker.advance_to(SessionPhase::Closed);
                    if error.is_closed_gracefully() {
                        let _ = write_half.shutdown().await;
                        GracefulClose::drain_until_peer_closes(frames.source_mut()).await;
                    } else {
                        write_half.abort();
                    }
                    drop(permit);
                }
            }
        });
    }
}
