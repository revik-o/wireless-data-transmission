use crate::beacon::Beacon;
use crate::discovery_constants::{BEACON_PREFIX, QUERY_PAYLOAD};
use crate::error::DiscoveryError;

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum DiscoveryMessage {
    Beacon(Beacon),
    Query,
}

impl DiscoveryMessage {
    pub fn encode(&self) -> Result<Vec<u8>, DiscoveryError> {
        match self {
            DiscoveryMessage::Query => Ok(QUERY_PAYLOAD.as_bytes().to_vec()),
            DiscoveryMessage::Beacon(beacon) => {
                beacon.validate()?;
                let body = serde_json::to_string(beacon)?;
                Ok(format!("{BEACON_PREFIX}{body}").into_bytes())
            }
        }
    }

    pub fn decode(datagram: &[u8]) -> Result<DiscoveryMessage, DiscoveryError> {
        if datagram == QUERY_PAYLOAD.as_bytes() {
            return Ok(DiscoveryMessage::Query);
        }
        let body = datagram
            .strip_prefix(BEACON_PREFIX.as_bytes())
            .ok_or(DiscoveryError::UnknownPrefix)?;
        let beacon: Beacon = serde_json::from_slice(body)?;
        beacon.validate()?;
        Ok(DiscoveryMessage::Beacon(beacon))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sample_beacon() -> Beacon {
        Beacon::builder()
            .device_name("Workstation")
            .fingerprint("0123456789abcdef")
            .tcp_port(47001)
            .build()
    }

    #[test]
    fn encodes_beacon_as_prefix_followed_by_json_with_contract_field_names() {
        let encoded = DiscoveryMessage::Beacon(sample_beacon()).encode().unwrap();
        assert_eq!(
            String::from_utf8(encoded).unwrap(),
            r#"WDT-S2 {"deviceName":"Workstation","fingerprint":"0123456789abcdef","port":47001}"#
        );
    }

    #[test]
    fn encodes_query_as_prefix_and_question_mark() {
        assert_eq!(DiscoveryMessage::Query.encode().unwrap(), b"WDT-S2 ?");
    }

    #[test]
    fn decodes_what_it_encodes() {
        let message = DiscoveryMessage::Beacon(sample_beacon());
        let decoded = DiscoveryMessage::decode(&message.encode().unwrap()).unwrap();
        assert_eq!(decoded, message);
    }

    #[test]
    fn decodes_query() {
        assert_eq!(
            DiscoveryMessage::decode(b"WDT-S2 ?").unwrap(),
            DiscoveryMessage::Query
        );
    }

    #[test]
    fn decodes_beacon_produced_by_the_android_codec() {
        let datagram =
            br#"WDT-S2 {"port":4711,"deviceName":"Pixel \"7\"","fingerprint":"fedcba9876543210"}"#;
        let decoded = DiscoveryMessage::decode(datagram).unwrap();
        assert_eq!(
            decoded,
            DiscoveryMessage::Beacon(
                Beacon::builder()
                    .device_name("Pixel \"7\"")
                    .fingerprint("fedcba9876543210")
                    .tcp_port(4711)
                    .build()
            )
        );
    }

    #[test]
    fn decodes_device_name_with_non_ascii_characters() {
        let message = DiscoveryMessage::Beacon(
            Beacon::builder()
                .device_name("Телефон Олега")
                .fingerprint("0123456789abcdef")
                .tcp_port(1)
                .build(),
        );
        let decoded = DiscoveryMessage::decode(&message.encode().unwrap()).unwrap();
        assert_eq!(decoded, message);
    }

    #[test]
    fn rejects_datagram_without_prefix() {
        assert!(matches!(
            DiscoveryMessage::decode(b"hello"),
            Err(DiscoveryError::UnknownPrefix)
        ));
    }

    #[test]
    fn rejects_beacon_with_malformed_json() {
        assert!(matches!(
            DiscoveryMessage::decode(b"WDT-S2 {not json"),
            Err(DiscoveryError::InvalidBody(_))
        ));
    }

    #[test]
    fn rejects_beacon_with_missing_field() {
        assert!(matches!(
            DiscoveryMessage::decode(br#"WDT-S2 {"deviceName":"a","port":1}"#),
            Err(DiscoveryError::InvalidBody(_))
        ));
    }

    #[test]
    fn rejects_beacon_with_short_fingerprint() {
        let datagram = br#"WDT-S2 {"deviceName":"a","fingerprint":"abc","port":1}"#;
        assert!(matches!(
            DiscoveryMessage::decode(datagram),
            Err(DiscoveryError::InvalidFingerprint)
        ));
    }

    #[test]
    fn rejects_beacon_with_uppercase_fingerprint() {
        let datagram = br#"WDT-S2 {"deviceName":"a","fingerprint":"0123456789ABCDEF","port":1}"#;
        assert!(matches!(
            DiscoveryMessage::decode(datagram),
            Err(DiscoveryError::InvalidFingerprint)
        ));
    }

    #[test]
    fn rejects_beacon_with_port_out_of_range() {
        let datagram =
            br#"WDT-S2 {"deviceName":"a","fingerprint":"0123456789abcdef","port":70000}"#;
        assert!(matches!(
            DiscoveryMessage::decode(datagram),
            Err(DiscoveryError::InvalidBody(_))
        ));
    }

    #[test]
    fn refuses_to_encode_beacon_with_invalid_fingerprint() {
        let beacon = Beacon::builder()
            .device_name("a")
            .fingerprint("zz")
            .tcp_port(1)
            .build();
        assert!(matches!(
            DiscoveryMessage::Beacon(beacon).encode(),
            Err(DiscoveryError::InvalidFingerprint)
        ));
    }
}
