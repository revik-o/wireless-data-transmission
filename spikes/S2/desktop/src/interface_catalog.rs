use std::net::Ipv4Addr;

use if_addrs::{IfAddr, Interface};

use crate::discovery_constants::EXCLUDED_INTERFACE_PREFIXES;
use crate::discovery_interface::DiscoveryInterface;
use crate::error::DiscoveryError;

pub fn discover_interfaces() -> Result<Vec<DiscoveryInterface>, DiscoveryError> {
    Ok(select_interfaces(if_addrs::get_if_addrs()?))
}

pub fn select_interfaces(interfaces: Vec<Interface>) -> Vec<DiscoveryInterface> {
    interfaces
        .into_iter()
        .filter(|interface| interface.is_oper_up() && !interface.is_loopback())
        .filter(|interface| !has_excluded_prefix(&interface.name))
        .filter_map(|interface| match interface.addr {
            IfAddr::V4(address) if !address.is_link_local() => Some(
                DiscoveryInterface::builder()
                    .name(interface.name)
                    .address(address.ip)
                    .netmask(address.netmask)
                    .maybe_broadcast_address(
                        address
                            .broadcast
                            .or_else(|| derive_broadcast_address(address.ip, address.netmask)),
                    )
                    .build(),
            ),
            _ => None,
        })
        .collect()
}

fn derive_broadcast_address(address: Ipv4Addr, netmask: Ipv4Addr) -> Option<Ipv4Addr> {
    let host_mask = !u32::from(netmask);
    (host_mask > 1).then(|| Ipv4Addr::from(u32::from(address) | host_mask))
}

fn has_excluded_prefix(interface_name: &str) -> bool {
    let lowercase_name = interface_name.to_lowercase();
    EXCLUDED_INTERFACE_PREFIXES
        .iter()
        .any(|prefix| lowercase_name.starts_with(prefix))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn derives_broadcast_address_from_address_and_netmask() {
        assert_eq!(
            derive_broadcast_address(Ipv4Addr::new(10, 77, 0, 1), Ipv4Addr::new(255, 255, 255, 0)),
            Some(Ipv4Addr::new(10, 77, 0, 255))
        );
    }

    #[test]
    fn derives_no_broadcast_address_for_point_to_point_prefixes() {
        for netmask in [
            Ipv4Addr::new(255, 255, 255, 254),
            Ipv4Addr::new(255, 255, 255, 255),
        ] {
            assert_eq!(
                derive_broadcast_address(Ipv4Addr::new(10, 0, 0, 1), netmask),
                None
            );
        }
    }

    #[test]
    fn excludes_virtual_interface_names() {
        for name in [
            "docker0", "veth12ab", "br-1f2e", "vboxnet0", "vmnet8", "tun0", "tap1", "wg0",
        ] {
            assert!(has_excluded_prefix(name), "{name}");
        }
    }

    #[test]
    fn keeps_wireless_and_ethernet_names() {
        for name in ["wlan0", "eth0", "enp3s0", "Wi-Fi", "Ethernet"] {
            assert!(!has_excluded_prefix(name), "{name}");
        }
    }

    #[test]
    fn selects_only_non_loopback_ipv4_interfaces() {
        let selected = select_interfaces(
            if_addrs::get_if_addrs()
                .unwrap()
                .into_iter()
                .filter(|interface| interface.is_loopback())
                .collect(),
        );
        assert!(selected.is_empty());
    }

    #[test]
    fn discovered_interfaces_have_ipv4_addresses_that_are_not_loopback() {
        for interface in discover_interfaces().unwrap() {
            assert!(!interface.address.is_loopback());
            assert_ne!(interface.address, Ipv4Addr::UNSPECIFIED);
        }
    }
}
