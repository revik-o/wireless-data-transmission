use std::net::Ipv4Addr;

use crate::ProtocolError;

const MAXIMUM_PREFIX_WITH_RESERVED_ADDRESSES: u8 = 30;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct LocalSubnet {
    pub interface_address: Ipv4Addr,
    pub prefix_length: u8,
}

impl LocalSubnet {
    pub fn network_address(self) -> Ipv4Addr {
        Ipv4Addr::from(u32::from(self.interface_address) & !self.host_mask())
    }

    pub fn broadcast_address(self) -> Ipv4Addr {
        Ipv4Addr::from(u32::from(self.interface_address) | self.host_mask())
    }

    pub fn has_reserved_addresses(self) -> bool {
        self.prefix_length <= MAXIMUM_PREFIX_WITH_RESERVED_ADDRESSES
    }

    fn host_mask(self) -> u32 {
        u32::MAX.checked_shr(u32::from(self.prefix_length)).unwrap_or(0)
    }

    pub fn parse(text: &str) -> Result<Self, ProtocolError> {
        let invalid = || ProtocolError::InvalidValue("subnet is not an IPv4 address and a prefix length");
        let (address_text, prefix_text) = text.split_once('/').ok_or_else(invalid)?;
        let prefix_length: u8 = prefix_text.parse().map_err(|_| invalid())?;
        ProtocolError::invalid_unless(prefix_length <= 32, "prefix length above 32")?;
        Ok(Self {
            interface_address: address_text.parse().map_err(|_| invalid())?,
            prefix_length,
        })
    }
}

#[cfg(test)]
mod tests {
    use std::net::Ipv4Addr;

    use super::LocalSubnet;

    #[test]
    fn computes_the_broadcast_address_for_each_prefix_length() {
        let broadcast = |text: &str| LocalSubnet::parse(text).unwrap().broadcast_address();

        assert_eq!(broadcast("192.168.1.0/24"), Ipv4Addr::new(192, 168, 1, 255));
        assert_eq!(broadcast("10.0.0.0/16"), Ipv4Addr::new(10, 0, 255, 255));
        assert_eq!(broadcast("10.1.2.3/32"), Ipv4Addr::new(10, 1, 2, 3));
        assert_eq!(broadcast("0.0.0.0/0"), Ipv4Addr::BROADCAST);
    }

    #[test]
    fn derives_network_and_broadcast_addresses_from_an_interface_address() {
        let subnet = LocalSubnet::parse("192.168.1.77/24").unwrap();

        assert_eq!(subnet.network_address(), Ipv4Addr::new(192, 168, 1, 0));
        assert_eq!(subnet.broadcast_address(), Ipv4Addr::new(192, 168, 1, 255));
    }

    #[test]
    fn only_prefixes_of_thirty_or_less_have_network_and_broadcast_addresses() {
        assert!(LocalSubnet::parse("10.0.0.0/30").unwrap().has_reserved_addresses());
        assert!(!LocalSubnet::parse("10.0.0.0/31").unwrap().has_reserved_addresses());
        assert!(!LocalSubnet::parse("10.0.0.1/32").unwrap().has_reserved_addresses());
    }

    #[test]
    fn rejects_text_without_a_prefix_or_with_one_above_thirty_two() {
        assert!(LocalSubnet::parse("192.168.1.0").is_err());
        assert!(LocalSubnet::parse("192.168.1.0/33").is_err());
    }
}
