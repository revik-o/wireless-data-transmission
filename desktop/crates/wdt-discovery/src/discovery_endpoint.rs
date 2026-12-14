use std::net::SocketAddrV4;

use wdt_protocol::ProtocolLimits;

pub struct DiscoveryEndpoint;

impl DiscoveryEndpoint {
    pub fn multicast_address() -> SocketAddrV4 {
        SocketAddrV4::new(
            ProtocolLimits::DISCOVERY_MULTICAST_GROUP,
            ProtocolLimits::DISCOVERY_PORT,
        )
    }
}

#[cfg(test)]
mod tests {
    use super::DiscoveryEndpoint;

    #[test]
    fn multicast_address_is_the_protocol_group_on_the_discovery_port() {
        let address = DiscoveryEndpoint::multicast_address();

        assert_eq!(address.to_string(), "239.255.47.1:47001");
        assert!(address.ip().is_multicast());
    }
}
