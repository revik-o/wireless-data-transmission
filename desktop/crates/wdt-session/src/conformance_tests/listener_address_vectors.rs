use std::net::Ipv4Addr;

use wdt_protocol::PresenceVisibility;

use crate::test_support::read_vector_cases;
use crate::{ListenerAddressSelection, NetworkInterface};

#[test]
fn every_listener_address_case_binds_the_addresses_the_vector_names() {
    let cases = read_vector_cases("qr/listener-addresses.json");
    assert_ne!(cases.len(), 0);
    for case in &cases {
        let visibility: PresenceVisibility = serde_json::from_value(case["visibility"].clone()).unwrap();
        let interfaces: Vec<NetworkInterface> = case["interfaces"]
            .as_array()
            .unwrap()
            .iter()
            .map(|interface| {
                NetworkInterface::builder()
                    .name(interface["name"].as_str().unwrap().to_owned())
                    .address(interface["address"].as_str().unwrap().parse().unwrap())
                    .prefix_length(u8::try_from(interface["prefixLength"].as_u64().unwrap()).unwrap())
                    .is_up(interface["up"].as_bool().unwrap())
                    .build()
            })
            .collect();
        let expected: Vec<Ipv4Addr> = case["expectedBoundAddresses"]
            .as_array()
            .unwrap()
            .iter()
            .map(|address| address.as_str().unwrap().parse().unwrap())
            .collect();

        let is_open = ListenerAddressSelection::is_open(visibility, case["pairingScreenOpen"].as_bool().unwrap());
        let bound = if is_open {
            ListenerAddressSelection::select(&interfaces)
        } else {
            Vec::new()
        };

        assert_eq!(bound, expected, "{}", case["name"]);
    }
}
