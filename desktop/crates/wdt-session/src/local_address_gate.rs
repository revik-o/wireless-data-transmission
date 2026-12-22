use std::net::Ipv4Addr;
use std::sync::Arc;

use wdt_protocol::{LocalAddressPolicy, LocalSubnet};

pub type AddressCheck = Arc<dyn Fn(Ipv4Addr) -> bool + Send + Sync>;

pub struct LocalAddressGate;

impl LocalAddressGate {
    pub fn local_network_only(local_subnets: impl Fn() -> Vec<LocalSubnet> + Send + Sync + 'static) -> AddressCheck {
        Arc::new(move |address| LocalAddressPolicy::check(address, &local_subnets()).is_ok())
    }
}

#[cfg(test)]
mod tests {
    use std::net::Ipv4Addr;

    use wdt_protocol::LocalSubnet;

    use super::LocalAddressGate;

    #[test]
    fn refuses_loopback_and_broadcast_and_accepts_a_private_host() {
        let subnets = || vec![LocalSubnet::parse("192.168.1.9/24").unwrap()];
        let check = LocalAddressGate::local_network_only(subnets);

        assert!(check(Ipv4Addr::new(192, 168, 1, 20)));
        assert!(!check(Ipv4Addr::new(192, 168, 1, 255)));
        assert!(!check(Ipv4Addr::LOCALHOST));
        assert!(!check(Ipv4Addr::new(8, 8, 8, 8)));
    }
}
