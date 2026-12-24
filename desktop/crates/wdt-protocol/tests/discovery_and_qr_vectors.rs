#[cfg(test)]
#[path = "support/hex_bytes.rs"]
mod hex_bytes;

#[cfg(test)]
#[path = "support/vector_loader.rs"]
mod vector_loader;

#[cfg(test)]
#[path = "support/vector_mismatches.rs"]
mod vector_mismatches;

#[cfg(test)]
mod discovery_and_qr_vectors {
    use std::net::Ipv4Addr;

    use crate::hex_bytes::hex_to_bytes;
    use crate::vector_loader::{read_cases, text_of};
    use crate::vector_mismatches::VectorMismatches;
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

    fn subject_of(file: &str, case: &Value) -> String {
        format!("{file}: {}", text_of(case, "name"))
    }

    #[test]
    fn every_discovery_payload_vector_passes() {
        let mut mismatches = VectorMismatches::default();
        for case in read_cases("discovery/payloads.json") {
            let subject = subject_of("discovery/payloads.json", &case);
            let outcome = DiscoveryPayload::decode(text_of(&case, "json").as_bytes());
            match (text_of(&case, "expected"), outcome) {
                ("valid", Ok(payload)) => {
                    if let Some(decoded) = case.get("decoded") {
                        mismatches.compare(&subject, decoded, &serde_json::to_value(&payload).unwrap());
                    }
                }
                ("valid", Err(error)) => mismatches.compare(&subject, &"valid", &error.to_string().as_str()),
                (_, outcome) => mismatches.compare(&subject, &Some(ProtocolError::DatagramDropped), &outcome.err()),
            }
        }
        mismatches.assert_none();
    }

    #[test]
    fn every_discovery_datagram_vector_passes() {
        let mut mismatches = VectorMismatches::default();
        for case in read_cases("discovery/datagrams.json") {
            let subject = subject_of("discovery/datagrams.json", &case);
            let outcome = DiscoveryDatagram::decode(&hex_to_bytes(text_of(&case, "datagramHex")));
            let expected = match text_of(&case, "expected") {
                "valid" => None,
                _ => Some(ProtocolError::DatagramDropped),
            };
            mismatches.compare(&subject, &expected, &outcome.err());
        }
        mismatches.assert_none();
    }

    #[test]
    fn every_qr_code_vector_passes() {
        let mut mismatches = VectorMismatches::default();
        for case in read_cases("qr/codes.json") {
            let subject = subject_of("qr/codes.json", &case);
            let outcome = QrPairingCode::parse(text_of(&case, "uri"), &subnets_of(&case));
            let actual = match &outcome {
                Ok(_) => "valid".to_owned(),
                Err(ProtocolError::InvalidQrCode) => "invalidCode".to_owned(),
                Err(ProtocolError::NewerVersionQrCode) => "newerVersion".to_owned(),
                Err(ProtocolError::AddressNotLocal) => "addressNotLocal".to_owned(),
                Err(error) => error.to_string(),
            };
            mismatches.compare(&subject, &text_of(&case, "expected").to_owned(), &actual);
            if let Ok(code) = outcome {
                let decoded = json!({
                    "host": code.host.to_string(),
                    "port": code.port.get(),
                    "fingerprint": code.fingerprint.as_text(),
                    "token": code.token.as_text(),
                    "name": code.name.as_text(),
                });
                mismatches.compare(&format!("{subject}: decoded"), &case["decoded"], &decoded);
            }
        }
        mismatches.assert_none();
    }

    #[test]
    fn every_address_vector_passes_as_a_manual_address_and_as_a_qr_host() {
        let mut mismatches = VectorMismatches::default();
        for case in read_cases("qr/addresses.json") {
            let subject = subject_of("qr/addresses.json", &case);
            let address_text = text_of(&case, "address");
            let address: Ipv4Addr = address_text.parse().unwrap();
            let as_manual_address = LocalAddressPolicy::check(address, &subnets_of(&case));
            let as_qr_host =
                QrPairingCode::parse(&VALID_CODE_TEMPLATE.replace("HOST", address_text), &subnets_of(&case));
            let expected = match text_of(&case, "expected") {
                "valid" => None,
                _ => Some(ProtocolError::AddressNotLocal),
            };
            mismatches.compare(
                &format!("{subject}: as a manual address"),
                &expected,
                &as_manual_address.err(),
            );
            mismatches.compare(&format!("{subject}: as a QR host"), &expected, &as_qr_host.err());
        }
        mismatches.assert_none();
    }

    #[test]
    fn keeps_a_payload_with_an_unknown_type_member_that_is_not_a_string() {
        let payload = r#"{"deviceFingerprint":"7c1c0c628ed61a161c08d51fd9c758baa80dca28b0c0a87811996c8f3301919b","deviceName":"Vector Laptop","deviceKind":"laptop","platform":"linux","operatingSystemVersion":"Debian 13","applicationVersion":"2.0.0","tcpPort":47002,"visibility":"everyone","networkMedium":"wifi","capabilities":["transfer"],"announcementSequence":7,"type":5}"#;

        assert!(DiscoveryPayload::decode(payload.as_bytes()).is_ok());
    }
}
