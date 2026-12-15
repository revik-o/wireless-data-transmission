use std::net::{SocketAddr, SocketAddrV4, UdpSocket};
use std::thread::sleep;
use std::time::Instant;

use crate::beacon::Beacon;
use crate::datagram_record::{DatagramRecord, RecordEvent};
use crate::discovery_constants::{
    ANNOUNCE_INTERVAL, GROUP_ADDRESS, MAXIMUM_DATAGRAM_BYTES, REPLY_WAIT,
};
use crate::discovery_interface::DiscoveryInterface;
use crate::discovery_message::DiscoveryMessage;
use crate::discovery_sockets::bind_send_socket;
use crate::error::DiscoveryError;
use crate::receive_failure::{ReceiveFailureAction, classify_receive_failure};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum AnnounceRoute {
    Multicast,
    SubnetBroadcast,
}

#[derive(Debug, Clone, bon::Builder)]
pub struct AnnounceSettings {
    pub port: u16,
    pub own_beacon: Beacon,
    pub interfaces: Vec<DiscoveryInterface>,
    pub count: usize,
    pub route: AnnounceRoute,
    pub should_send_query: bool,
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct AnnounceReport {
    pub sent_count: usize,
    pub connection_reset_ignored_count: usize,
}

pub fn announce(
    settings: &AnnounceSettings,
    mut on_record: impl FnMut(&DatagramRecord),
) -> Result<AnnounceReport, DiscoveryError> {
    let message = if settings.should_send_query {
        DiscoveryMessage::Query
    } else {
        DiscoveryMessage::Beacon(settings.own_beacon.clone())
    };
    let payload = message.encode()?;
    let mut report = AnnounceReport::default();
    for interface in &settings.interfaces {
        let Some(destination) = destination_for(settings, interface) else {
            continue;
        };
        let socket = bind_send_socket(interface)?;
        for repetition in 0..settings.count {
            if repetition > 0 {
                sleep(ANNOUNCE_INTERVAL);
            }
            socket.send_to(&payload, destination)?;
            report.sent_count += 1;
        }
        if settings.should_send_query {
            report.connection_reset_ignored_count +=
                collect_replies(settings, &socket, &mut on_record)?;
        }
    }
    Ok(report)
}

fn destination_for(
    settings: &AnnounceSettings,
    interface: &DiscoveryInterface,
) -> Option<SocketAddrV4> {
    match settings.route {
        AnnounceRoute::Multicast => Some(SocketAddrV4::new(GROUP_ADDRESS, settings.port)),
        AnnounceRoute::SubnetBroadcast => interface
            .broadcast_address
            .map(|address| SocketAddrV4::new(address, settings.port)),
    }
}

fn collect_replies(
    settings: &AnnounceSettings,
    socket: &UdpSocket,
    on_record: &mut impl FnMut(&DatagramRecord),
) -> Result<usize, DiscoveryError> {
    let deadline = Instant::now() + REPLY_WAIT;
    let mut buffer = [0u8; MAXIMUM_DATAGRAM_BYTES];
    let mut connection_reset_ignored_count = 0;
    while Instant::now() < deadline {
        let (length, source) = match socket.recv_from(&mut buffer) {
            Ok(received) => received,
            Err(failure) => match classify_receive_failure(failure.kind()) {
                ReceiveFailureAction::Abort => return Err(failure.into()),
                ReceiveFailureAction::CountAndContinue => {
                    connection_reset_ignored_count += 1;
                    continue;
                }
                ReceiveFailureAction::ContinueSilently => continue,
            },
        };
        let SocketAddr::V4(source) = source else {
            continue;
        };
        if let Ok(DiscoveryMessage::Beacon(beacon)) = DiscoveryMessage::decode(&buffer[..length])
            && beacon.fingerprint != settings.own_beacon.fingerprint
        {
            on_record(&DatagramRecord::for_beacon(
                RecordEvent::Reply,
                source,
                &beacon,
                None,
            ));
        }
    }
    Ok(connection_reset_ignored_count)
}
