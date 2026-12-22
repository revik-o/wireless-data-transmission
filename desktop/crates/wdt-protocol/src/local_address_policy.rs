use std::net::Ipv4Addr;

use crate::{LocalSubnet, ProtocolError};

pub struct LocalAddressPolicy;

impl LocalAddressPolicy {
    pub fn check(address: Ipv4Addr, local_subnets: &[LocalSubnet]) -> Result<(), ProtocolError> {
        let octets = address.octets();
        let is_private_or_link_local = octets[0] == 10
            || (octets[0] == 172 && (16..=31).contains(&octets[1]))
            || (octets[0] == 192 && octets[1] == 168)
            || (octets[0] == 169 && octets[1] == 254);
        let is_reserved_in_a_local_subnet = local_subnets.iter().any(|subnet| {
            subnet.has_reserved_addresses()
                && (address == subnet.network_address() || address == subnet.broadcast_address())
        });
        if is_private_or_link_local && !is_reserved_in_a_local_subnet {
            Ok(())
        } else {
            Err(ProtocolError::AddressNotLocal)
        }
    }
}

#[cfg(test)]
mod tests {
    use std::net::Ipv4Addr;

    use super::LocalAddressPolicy;
    use crate::{LocalSubnet, ProtocolError};

    fn subnets(texts: &[&str]) -> Vec<LocalSubnet> {
        texts.iter().map(|text| LocalSubnet::parse(text).unwrap()).collect()
    }

    fn check(address: [u8; 4], texts: &[&str]) -> Result<(), ProtocolError> {
        LocalAddressPolicy::check(Ipv4Addr::from(address), &subnets(texts))
    }

    #[test]
    fn refuses_the_network_and_broadcast_address_of_a_subnet() {
        assert_eq!(
            check([192, 168, 1, 0], &["192.168.1.9/24"]),
            Err(ProtocolError::AddressNotLocal)
        );
        assert_eq!(
            check([192, 168, 1, 255], &["192.168.1.9/24"]),
            Err(ProtocolError::AddressNotLocal)
        );
    }

    #[test]
    fn refuses_the_broadcast_address_of_a_second_interface() {
        let both = ["192.168.1.9/24", "10.0.0.5/16"];

        assert_eq!(check([10, 0, 255, 255], &both), Err(ProtocolError::AddressNotLocal));
        assert!(check([10, 1, 255, 255], &both).is_ok());
    }

    #[test]
    fn treats_every_address_of_a_slash_31_or_slash_32_subnet_as_a_host() {
        assert!(check([10, 0, 0, 0], &["10.0.0.1/31"]).is_ok());
        assert!(check([10, 0, 0, 1], &["10.0.0.1/31"]).is_ok());
        assert!(check([10, 0, 0, 7], &["10.0.0.7/32"]).is_ok());
    }

    #[test]
    fn judges_an_address_outside_every_local_subnet_by_the_private_ranges_alone() {
        assert!(check([192, 168, 5, 0], &["192.168.1.9/24"]).is_ok());
        assert_eq!(
            check([8, 8, 8, 8], &["192.168.1.9/24"]),
            Err(ProtocolError::AddressNotLocal)
        );
        assert!(check([192, 168, 5, 255], &[]).is_ok());
    }
}
