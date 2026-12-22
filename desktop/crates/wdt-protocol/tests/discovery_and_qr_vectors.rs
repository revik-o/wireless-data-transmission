#[cfg(test)]
#[path = "support/vector_loader.rs"]
mod vector_loader;

#[cfg(test)]
mod discovery_and_qr_vectors {
    use std::net::Ipv4Addr;

    use crate::vector_loader::{hex_to_bytes, read_cases, text_of};
    use serde_json::{Value, json};
    use wdt_protocol::{
        DiscoveryDatagram, DiscoveryPayload, LocalAddressPolicy, LocalSubnet, ProtocolError, QrPairingCode,
    };

    const VALID_CODE_TEMPLATE: &str = "wdt://pair?version=1&host=HOST&port=47002&fingerprint=7c1c0c628ed61a161c08d51fd9c758baa80dca28b0c0a87811996c8f3301919b&token=JBSWY3DPEHPK3PXPJBSWY3DPEE&name=Vector%20Phone";

    fn subnets_of(case: &Value) -> Vec<LocalSubnet> {
        let context = &case["context"];
        let primary = context["localSubnet"].as_str();
        let additional = context["additionalLocalSubnets"]
            .as_array()
            .into_iter()
            .flatten()
            .map(|subnet| subnet.as_str().unwrap());
        primary
            .into_iter()
            .chain(additional)
            .map(|text| LocalSubnet::parse(text).unwrap())
            .collect()
    }

    #[test]
    fn every_discovery_payload_vector_passes() {
        for case in read_cases("discovery/payloads.json") {
            let name = text_of(&case, "name");
            let outcome = DiscoveryPayload::decode(text_of(&case, "json").as_bytes());
            match text_of(&case, "expected") {
                "valid" => {
                    let payload = outcome.unwrap_or_else(|error| panic!("{name}: {error}"));
                    if let Some(decoded) = case.get("decoded") {
                        assert_eq!(&serde_json::to_value(&payload).unwrap(), decoded, "{name}");
                    }
                }
                _ => assert_eq!(outcome.err(), Some(ProtocolError::DatagramDropped), "{name}"),
            }
        }
    }

    #[test]
    fn every_discovery_datagram_vector_passes() {
        for case in read_cases("discovery/datagrams.json") {
            let name = text_of(&case, "name");
            let outcome = DiscoveryDatagram::decode(&hex_to_bytes(text_of(&case, "datagramHex")));
            match text_of(&case, "expected") {
                "valid" => assert!(outcome.is_ok(), "{name}: {outcome:?}"),
                _ => assert_eq!(outcome.err(), Some(ProtocolError::DatagramDropped), "{name}"),
            }
        }
    }

    #[test]
    fn every_qr_code_vector_passes() {
        for case in read_cases("qr/codes.json") {
            let name = text_of(&case, "name");
            let outcome = QrPairingCode::parse(text_of(&case, "uri"), &subnets_of(&case));
            match (text_of(&case, "expected"), outcome) {
                ("valid", Ok(code)) => {
                    let decoded = json!({
                        "host": code.host.to_string(),
                        "port": code.port.get(),
                        "fingerprint": code.fingerprint.as_text(),
                        "token": code.token.as_text(),
                        "name": code.name.as_text(),
                    });
                    assert_eq!(decoded, case["decoded"], "{name}");
                }
                ("invalidCode", Err(error)) => assert_eq!(error, ProtocolError::InvalidQrCode, "{name}"),
                ("newerVersion", Err(error)) => assert_eq!(error, ProtocolError::NewerVersionQrCode, "{name}"),
                ("addressNotLocal", Err(error)) => assert_eq!(error, ProtocolError::AddressNotLocal, "{name}"),
                (expected, outcome) => panic!("{name}: expected {expected}, got {outcome:?}"),
            }
        }
    }

    #[test]
    fn every_address_vector_passes_as_a_manual_address_and_as_a_qr_host() {
        for case in read_cases("qr/addresses.json") {
            let name = text_of(&case, "name");
            let address_text = text_of(&case, "address");
            let address: Ipv4Addr = address_text.parse().unwrap();
            let as_manual_address = LocalAddressPolicy::check(address, &subnets_of(&case));
            let as_qr_host =
                QrPairingCode::parse(&VALID_CODE_TEMPLATE.replace("HOST", address_text), &subnets_of(&case));
            if text_of(&case, "expected") == "valid" {
                assert!(as_manual_address.is_ok() && as_qr_host.is_ok(), "{name}");
            } else {
                assert_eq!(as_manual_address, Err(ProtocolError::AddressNotLocal), "{name}");
                assert_eq!(as_qr_host.err(), Some(ProtocolError::AddressNotLocal), "{name}");
            }
        }
    }

    #[test]
    fn keeps_a_payload_with_an_unknown_type_member_that_is_not_a_string() {
        let payload = r#"{"deviceFingerprint":"7c1c0c628ed61a161c08d51fd9c758baa80dca28b0c0a87811996c8f3301919b","deviceName":"Vector Laptop","deviceKind":"laptop","platform":"linux","operatingSystemVersion":"Debian 13","applicationVersion":"2.0.0","tcpPort":47002,"visibility":"everyone","networkMedium":"wifi","capabilities":["transfer"],"announcementSequence":7,"type":5}"#;

        assert!(DiscoveryPayload::decode(payload.as_bytes()).is_ok());
    }
}
