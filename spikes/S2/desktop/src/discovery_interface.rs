use std::net::Ipv4Addr;

#[derive(Debug, Clone, PartialEq, Eq, bon::Builder)]
pub struct DiscoveryInterface {
    #[builder(into)]
    pub name: String,
    pub address: Ipv4Addr,
    pub netmask: Ipv4Addr,
    pub broadcast_address: Option<Ipv4Addr>,
}

impl DiscoveryInterface {
    pub fn contains(&self, candidate: Ipv4Addr) -> bool {
        let mask = u32::from(self.netmask);
        u32::from(candidate) & mask == u32::from(self.address) & mask
    }
}

pub fn interface_name_containing(
    interfaces: &[DiscoveryInterface],
    candidate: Ipv4Addr,
) -> Option<String> {
    interfaces
        .iter()
        .find(|interface| interface.contains(candidate))
        .map(|interface| interface.name.clone())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn wireless_interface() -> DiscoveryInterface {
        DiscoveryInterface::builder()
            .name("wlan0")
            .address(Ipv4Addr::new(192, 168, 0, 183))
            .netmask(Ipv4Addr::new(255, 255, 255, 0))
            .broadcast_address(Ipv4Addr::new(192, 168, 0, 255))
            .build()
    }

    #[test]
    fn contains_address_in_same_subnet() {
        assert!(wireless_interface().contains(Ipv4Addr::new(192, 168, 0, 7)));
    }

    #[test]
    fn does_not_contain_address_in_other_subnet() {
        assert!(!wireless_interface().contains(Ipv4Addr::new(192, 168, 1, 7)));
    }

    #[test]
    fn finds_interface_name_for_source_address() {
        let interfaces = vec![wireless_interface()];
        assert_eq!(
            interface_name_containing(&interfaces, Ipv4Addr::new(192, 168, 0, 9)),
            Some("wlan0".to_string())
        );
        assert_eq!(
            interface_name_containing(&interfaces, Ipv4Addr::LOCALHOST),
            None
        );
    }
}
