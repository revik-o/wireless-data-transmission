use std::net::SocketAddrV4;

use serde::Serialize;

use crate::beacon::Beacon;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub enum RecordEvent {
    Received,
    Reply,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub enum RecordKind {
    Beacon,
    Query,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, bon::Builder)]
#[serde(rename_all = "camelCase")]
pub struct DatagramRecord {
    pub event: RecordEvent,
    pub kind: RecordKind,
    #[builder(into)]
    pub source: String,
    pub fingerprint: Option<String>,
    pub device_name: Option<String>,
    pub tcp_port: Option<u16>,
    pub interface: Option<String>,
    pub answered: bool,
}

impl DatagramRecord {
    pub fn for_beacon(
        event: RecordEvent,
        source: SocketAddrV4,
        beacon: &Beacon,
        interface: Option<String>,
    ) -> DatagramRecord {
        DatagramRecord::builder()
            .event(event)
            .kind(RecordKind::Beacon)
            .source(source.to_string())
            .fingerprint(beacon.fingerprint.clone())
            .device_name(beacon.device_name.clone())
            .tcp_port(beacon.tcp_port)
            .maybe_interface(interface)
            .answered(false)
            .build()
    }

    pub fn for_query(
        source: SocketAddrV4,
        interface: Option<String>,
        answered: bool,
    ) -> DatagramRecord {
        DatagramRecord::builder()
            .event(RecordEvent::Received)
            .kind(RecordKind::Query)
            .source(source.to_string())
            .maybe_interface(interface)
            .answered(answered)
            .build()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::net::Ipv4Addr;

    #[test]
    fn serializes_beacon_record_with_camel_case_names() {
        let beacon = Beacon::builder()
            .device_name("Pixel")
            .fingerprint("0123456789abcdef")
            .tcp_port(9)
            .build();
        let record = DatagramRecord::for_beacon(
            RecordEvent::Received,
            SocketAddrV4::new(Ipv4Addr::new(10, 0, 2, 16), 4000),
            &beacon,
            Some("wlan0".to_string()),
        );
        let json = serde_json::to_value(&record).unwrap();
        assert_eq!(json["event"], "received");
        assert_eq!(json["kind"], "beacon");
        assert_eq!(json["source"], "10.0.2.16:4000");
        assert_eq!(json["deviceName"], "Pixel");
        assert_eq!(json["tcpPort"], 9);
        assert_eq!(json["interface"], "wlan0");
    }

    #[test]
    fn serializes_query_record_without_fingerprint() {
        let record =
            DatagramRecord::for_query(SocketAddrV4::new(Ipv4Addr::LOCALHOST, 5000), None, true);
        let json = serde_json::to_value(&record).unwrap();
        assert_eq!(json["kind"], "query");
        assert!(json["fingerprint"].is_null());
        assert_eq!(json["answered"], true);
    }
}
