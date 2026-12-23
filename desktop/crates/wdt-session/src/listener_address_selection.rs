use std::net::Ipv4Addr;

use wdt_protocol::{LocalAddressPolicy, LocalSubnet, PresenceVisibility};

use crate::NetworkInterface;

pub struct ListenerAddressSelection;

impl ListenerAddressSelection {
    pub fn is_open(visibility: PresenceVisibility, is_pairing_screen_open: bool) -> bool {
        visibility != PresenceVisibility::Hidden || is_pairing_screen_open
    }

    pub fn select(interfaces: &[NetworkInterface]) -> Vec<Ipv4Addr> {
        let up_interfaces: Vec<&NetworkInterface> = interfaces.iter().filter(|interface| interface.is_up).collect();
        let local_subnets: Vec<LocalSubnet> = up_interfaces
            .iter()
            .map(|interface| LocalSubnet {
                interface_address: interface.address,
                prefix_length: interface.prefix_length,
            })
            .collect();
        let mut selected = Vec::new();
        for interface in up_interfaces {
            let is_allowed = LocalAddressPolicy::check(interface.address, &local_subnets).is_ok();
            if is_allowed && !selected.contains(&interface.address) {
                selected.push(interface.address);
            }
        }
        selected
    }
}

#[cfg(test)]
mod tests {
    use std::net::Ipv4Addr;

    use wdt_protocol::PresenceVisibility;

    use super::ListenerAddressSelection;
    use crate::NetworkInterface;

    fn interface(address: [u8; 4], prefix_length: u8, is_up: bool) -> NetworkInterface {
        NetworkInterface::builder()
            .name("test0".to_owned())
            .address(Ipv4Addr::from(address))
            .prefix_length(prefix_length)
            .is_up(is_up)
            .build()
    }

    #[test]
    fn selects_up_private_addresses_once_and_never_loopback_or_the_unspecified_address() {
        let interfaces = [
            interface([192, 168, 1, 10], 24, true),
            interface([127, 0, 0, 1], 8, true),
            interface([0, 0, 0, 0], 8, true),
            interface([10, 0, 0, 5], 24, false),
            interface([192, 168, 1, 10], 24, true),
        ];

        assert_eq!(
            ListenerAddressSelection::select(&interfaces),
            vec![Ipv4Addr::new(192, 168, 1, 10)]
        );
    }

    #[test]
    fn only_a_hidden_device_with_the_pairing_screen_closed_has_no_listener() {
        assert!(!ListenerAddressSelection::is_open(PresenceVisibility::Hidden, false));
        assert!(ListenerAddressSelection::is_open(PresenceVisibility::Hidden, true));
        assert!(ListenerAddressSelection::is_open(
            PresenceVisibility::TrustedOnly,
            false
        ));
    }
}
