use std::net::{SocketAddr, SocketAddrV4, UdpSocket};
use std::time::{Duration, Instant};

use serde::Serialize;

use crate::beacon::Beacon;
use crate::datagram_record::{DatagramRecord, RecordEvent};
use crate::discovery_constants::MAXIMUM_DATAGRAM_BYTES;
use crate::discovery_interface::{DiscoveryInterface, interface_name_containing};
use crate::discovery_message::DiscoveryMessage;
use crate::discovery_sockets::{MembershipReport, bind_receive_socket, join_group_on_interfaces};
use crate::error::DiscoveryError;
use crate::receive_failure::{ReceiveFailureAction, classify_receive_failure};

#[derive(Debug, Clone, bon::Builder)]
pub struct ListenerSettings {
    pub port: u16,
    pub own_beacon: Beacon,
    pub interfaces: Vec<DiscoveryInterface>,
    #[builder(default = true)]
    pub should_join_group: bool,
    #[builder(default = false)]
    pub should_receive_unjoined_groups: bool,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ListenerSummary {
    pub received_count: usize,
    pub answered_query_count: usize,
    pub own_beacons_dropped_count: usize,
    pub malformed_datagram_count: usize,
    pub connection_reset_ignored_count: usize,
}

#[derive(bon::Builder)]
pub struct BeaconListener {
    socket: UdpSocket,
    own_beacon: Beacon,
    interfaces: Vec<DiscoveryInterface>,
    membership: MembershipReport,
}

impl BeaconListener {
    pub fn bind(settings: ListenerSettings) -> Result<BeaconListener, DiscoveryError> {
        let socket = bind_receive_socket(settings.port, settings.should_receive_unjoined_groups)?;
        let membership = if settings.should_join_group {
            join_group_on_interfaces(&socket, &settings.interfaces)
        } else {
            MembershipReport {
                joined_interfaces: Vec::new(),
                failed_interfaces: Vec::new(),
            }
        };
        Ok(BeaconListener::builder()
            .socket(socket)
            .own_beacon(settings.own_beacon)
            .interfaces(settings.interfaces)
            .membership(membership)
            .build())
    }

    pub fn membership(&self) -> &MembershipReport {
        &self.membership
    }

    pub fn local_port(&self) -> Result<u16, DiscoveryError> {
        Ok(self.socket.local_addr()?.port())
    }

    pub fn run_for(
        &self,
        duration: Duration,
        mut on_record: impl FnMut(&DatagramRecord),
    ) -> Result<ListenerSummary, DiscoveryError> {
        let deadline = Instant::now() + duration;
        let mut summary = ListenerSummary::default();
        let mut buffer = [0u8; MAXIMUM_DATAGRAM_BYTES];
        while Instant::now() < deadline {
            let (length, source) = match self.socket.recv_from(&mut buffer) {
                Ok(received) => received,
                Err(failure) => match classify_receive_failure(failure.kind()) {
                    ReceiveFailureAction::ContinueSilently => continue,
                    ReceiveFailureAction::CountAndContinue => {
                        summary.connection_reset_ignored_count += 1;
                        continue;
                    }
                    ReceiveFailureAction::Abort => return Err(failure.into()),
                },
            };
            let SocketAddr::V4(source) = source else {
                continue;
            };
            self.handle_datagram(&buffer[..length], source, &mut summary, &mut on_record);
        }
        Ok(summary)
    }

    fn handle_datagram(
        &self,
        datagram: &[u8],
        source: SocketAddrV4,
        summary: &mut ListenerSummary,
        on_record: &mut impl FnMut(&DatagramRecord),
    ) {
        let interface = interface_name_containing(&self.interfaces, *source.ip());
        match DiscoveryMessage::decode(datagram) {
            Err(_) => summary.malformed_datagram_count += 1,
            Ok(DiscoveryMessage::Beacon(beacon)) => {
                if beacon.fingerprint == self.own_beacon.fingerprint {
                    summary.own_beacons_dropped_count += 1;
                    return;
                }
                summary.received_count += 1;
                on_record(&DatagramRecord::for_beacon(
                    RecordEvent::Received,
                    source,
                    &beacon,
                    interface,
                ));
            }
            Ok(DiscoveryMessage::Query) => {
                summary.received_count += 1;
                let answered = self.answer_query(source);
                if answered {
                    summary.answered_query_count += 1;
                }
                on_record(&DatagramRecord::for_query(source, interface, answered));
            }
        }
    }

    fn answer_query(&self, source: SocketAddrV4) -> bool {
        DiscoveryMessage::Beacon(self.own_beacon.clone())
            .encode()
            .ok()
            .and_then(|reply| self.socket.send_to(&reply, source).ok())
            .is_some()
    }
}
