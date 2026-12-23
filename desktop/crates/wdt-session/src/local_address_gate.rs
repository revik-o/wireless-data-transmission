use std::net::Ipv4Addr;

use tokio::sync::watch;
use wdt_protocol::{LocalAddressPolicy, LocalSubnet};

use crate::NetworkInterface;

pub(crate) struct LocalAddressGate {
    interfaces: watch::Receiver<Vec<NetworkInterface>>,
    #[cfg(test)]
    allows_loopback: bool,
}

impl LocalAddressGate {
    #[cfg(not(test))]
    pub(crate) fn new(interfaces: watch::Receiver<Vec<NetworkInterface>>) -> Self {
        Self { interfaces }
    }

    #[cfg(test)]
    pub(crate) fn new(interfaces: watch::Receiver<Vec<NetworkInterface>>, allows_loopback: bool) -> Self {
        Self {
            interfaces,
            allows_loopback,
        }
    }

    pub(crate) fn admits(&self, address: Ipv4Addr) -> bool {
        #[cfg(test)]
        if self.allows_loopback && address.is_loopback() {
            return true;
        }
        let local_subnets: Vec<LocalSubnet> = self
            .interfaces
            .borrow()
            .iter()
            .filter(|interface| interface.is_up)
            .map(|interface| LocalSubnet {
                interface_address: interface.address,
                prefix_length: interface.prefix_length,
            })
            .collect();
        LocalAddressPolicy::check(address, &local_subnets).is_ok()
    }
}

#[cfg(test)]
mod tests {
    use std::net::Ipv4Addr;

    use tokio::sync::watch;

    use super::LocalAddressGate;
    use crate::NetworkInterface;

    fn private_interface() -> NetworkInterface {
        NetworkInterface::builder()
            .name("wlan0".to_owned())
            .address(Ipv4Addr::new(192, 168, 1, 9))
            .prefix_length(24)
            .is_up(true)
            .build()
    }

    #[test]
    fn refuses_loopback_and_broadcast_and_accepts_a_private_host() {
        let (_source, interfaces) = watch::channel(vec![private_interface()]);
        let gate = LocalAddressGate::new(interfaces, false);

        assert!(gate.admits(Ipv4Addr::new(192, 168, 1, 20)));
        assert!(!gate.admits(Ipv4Addr::new(192, 168, 1, 255)));
        assert!(!gate.admits(Ipv4Addr::LOCALHOST));
        assert!(!gate.admits(Ipv4Addr::new(8, 8, 8, 8)));
    }

    #[test]
    fn admits_loopback_only_with_the_test_option() {
        let (_source, interfaces) = watch::channel(vec![private_interface()]);
        let gate = LocalAddressGate::new(interfaces, true);

        assert!(gate.admits(Ipv4Addr::LOCALHOST));
        assert!(!gate.admits(Ipv4Addr::new(8, 8, 8, 8)));
    }
}
