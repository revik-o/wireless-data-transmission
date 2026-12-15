use std::net::{Ipv4Addr, SocketAddrV4, UdpSocket};

use socket2::{Domain, Protocol, Socket, Type};

use crate::discovery_constants::{GROUP_ADDRESS, MULTICAST_TIME_TO_LIVE, RECEIVE_POLL_INTERVAL};
use crate::discovery_interface::DiscoveryInterface;
use crate::error::DiscoveryError;

pub struct MembershipReport {
    pub joined_interfaces: Vec<String>,
    pub failed_interfaces: Vec<String>,
}

pub fn bind_receive_socket(
    port: u16,
    should_receive_unjoined_groups: bool,
) -> Result<UdpSocket, DiscoveryError> {
    let socket = Socket::new(Domain::IPV4, Type::DGRAM, Some(Protocol::UDP))?;
    socket.set_reuse_address(true)?;
    #[cfg(target_os = "linux")]
    socket.set_reuse_port(true)?;
    #[cfg(target_os = "linux")]
    socket.set_multicast_all_v4(should_receive_unjoined_groups)?;
    #[cfg(not(target_os = "linux"))]
    let _ = should_receive_unjoined_groups;
    socket.set_multicast_loop_v4(true)?;
    socket.set_multicast_ttl_v4(MULTICAST_TIME_TO_LIVE)?;
    socket.set_broadcast(true)?;
    socket.bind(&SocketAddrV4::new(Ipv4Addr::UNSPECIFIED, port).into())?;
    socket.set_read_timeout(Some(RECEIVE_POLL_INTERVAL))?;
    Ok(socket.into())
}

pub fn join_group_on_interfaces(
    socket: &UdpSocket,
    interfaces: &[DiscoveryInterface],
) -> MembershipReport {
    let mut report = MembershipReport {
        joined_interfaces: Vec::new(),
        failed_interfaces: Vec::new(),
    };
    for interface in interfaces {
        match socket.join_multicast_v4(&GROUP_ADDRESS, &interface.address) {
            Ok(()) => report.joined_interfaces.push(interface.name.clone()),
            Err(_) => report.failed_interfaces.push(interface.name.clone()),
        }
    }
    report
}

pub fn bind_send_socket(interface: &DiscoveryInterface) -> Result<UdpSocket, DiscoveryError> {
    let socket = Socket::new(Domain::IPV4, Type::DGRAM, Some(Protocol::UDP))?;
    socket.set_multicast_if_v4(&interface.address)?;
    socket.set_multicast_ttl_v4(MULTICAST_TIME_TO_LIVE)?;
    socket.set_multicast_loop_v4(true)?;
    socket.set_broadcast(true)?;
    socket.bind(&SocketAddrV4::new(interface.address, 0).into())?;
    socket.set_read_timeout(Some(RECEIVE_POLL_INTERVAL))?;
    Ok(socket.into())
}
