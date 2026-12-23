#![no_main]

use std::net::Ipv4Addr;

use libfuzzer_sys::fuzz_target;
use wdt_protocol::{LocalSubnet, QrPairingCode};

const LOCAL_SUBNETS: [LocalSubnet; 5] = [
    LocalSubnet {
        interface_address: Ipv4Addr::new(192, 168, 1, 0),
        prefix_length: 24,
    },
    LocalSubnet {
        interface_address: Ipv4Addr::new(10, 0, 0, 0),
        prefix_length: 24,
    },
    LocalSubnet {
        interface_address: Ipv4Addr::new(192, 168, 1, 4),
        prefix_length: 31,
    },
    LocalSubnet {
        interface_address: Ipv4Addr::new(192, 168, 1, 9),
        prefix_length: 32,
    },
    LocalSubnet {
        interface_address: Ipv4Addr::new(192, 168, 1, 12),
        prefix_length: 30,
    },
];

fuzz_target!(|uri_bytes: &[u8]| {
    let Ok(uri) = std::str::from_utf8(uri_bytes) else {
        return;
    };
    let Ok(code) = QrPairingCode::parse(uri, &LOCAL_SUBNETS) else {
        return;
    };
    assert!(code.host.is_private() || code.host.is_link_local());
    assert!(LOCAL_SUBNETS.iter().all(|subnet| {
        !subnet.has_reserved_addresses()
            || (code.host != subnet.network_address() && code.host != subnet.broadcast_address())
    }));
});
