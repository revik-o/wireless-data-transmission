use std::net::Ipv4Addr;
use std::time::Duration;

pub const GROUP_ADDRESS: Ipv4Addr = Ipv4Addr::new(239, 255, 47, 1);
pub const DISCOVERY_PORT: u16 = 47001;
pub const MULTICAST_TIME_TO_LIVE: u32 = 1;
pub const BEACON_PREFIX: &str = "WDT-S2 ";
pub const QUERY_PAYLOAD: &str = "WDT-S2 ?";
pub const MAXIMUM_DATAGRAM_BYTES: usize = 1024;
pub const FINGERPRINT_LENGTH: usize = 16;
pub const RECEIVE_POLL_INTERVAL: Duration = Duration::from_millis(200);
pub const ANNOUNCE_INTERVAL: Duration = Duration::from_millis(200);
pub const REPLY_WAIT: Duration = Duration::from_millis(1500);
pub const EXCLUDED_INTERFACE_PREFIXES: [&str; 8] = [
    "docker", "veth", "br-", "vboxnet", "vmnet", "tun", "tap", "wg",
];
