#![no_main]

use libfuzzer_sys::fuzz_target;
use wdt_protocol::DiscoveryDatagram;

fuzz_target!(|datagram: &[u8]| {
    let _ = DiscoveryDatagram::decode(datagram);
});
