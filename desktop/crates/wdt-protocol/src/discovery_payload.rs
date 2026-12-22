use serde::{Deserialize, Serialize};

use crate::lexical_scan::LexicalScanner;
use crate::object_only::wire_object;
use crate::{
    AnnouncementSequence, ApplicationVersion, CapabilityList, CrossFieldRules, DeviceKind, DeviceName,
    DiscoveryVisibility, LowercaseHexDigest, NetworkMedium, OperatingSystemVersion, Platform, ProtocolError,
    ProtocolLimits, TcpPort, WifiBand,
};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct DiscoveryPayload {
    pub device_fingerprint: LowercaseHexDigest,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub device_name: Option<DeviceName>,
    pub device_kind: DeviceKind,
    pub platform: Platform,
    pub operating_system_version: OperatingSystemVersion,
    pub application_version: ApplicationVersion,
    pub tcp_port: TcpPort,
    pub visibility: DiscoveryVisibility,
    pub network_medium: NetworkMedium,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub wifi_band: Option<WifiBand>,
    pub capabilities: CapabilityList,
    pub announcement_sequence: AnnouncementSequence,
}

wire_object!(DiscoveryPayload);

impl DiscoveryPayload {
    pub fn decode(body: &[u8]) -> Result<Self, ProtocolError> {
        let allowed = MINIMUM_PAYLOAD_BYTES..=ProtocolLimits::MAXIMUM_DISCOVERY_PAYLOAD_BYTES;
        let dropped = |_| ProtocolError::DatagramDropped;
        ProtocolError::violation_unless(allowed.contains(&body.len())).map_err(dropped)?;
        let scan = LexicalScanner::scan(body, false).map_err(dropped)?;
        ProtocolError::malformed_unless(!scan.breaks_lexical_rules).map_err(dropped)?;
        let payload: Self = serde_json::from_slice(body).map_err(|_| ProtocolError::DatagramDropped)?;
        payload.check_cross_field_rules().map_err(dropped)?;
        Ok(payload)
    }
}

impl CrossFieldRules for DiscoveryPayload {
    fn check_cross_field_rules(&self) -> Result<(), ProtocolError> {
        ProtocolError::malformed_unless(
            (self.visibility == DiscoveryVisibility::Everyone) == self.device_name.is_some(),
        )
    }
}

const MINIMUM_PAYLOAD_BYTES: usize = 2;
