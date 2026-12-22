use serde::{Deserialize, Serialize};

use crate::object_only::wire_object;
use crate::{
    ApplicationVersion, CapabilityList, DeviceKind, DeviceName, OperatingSystemVersion, ParallelStreamCount, Platform,
    ProtocolVersionNumber,
};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, bon::Builder)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub struct DeviceHello {
    pub device_name: DeviceName,
    pub device_kind: DeviceKind,
    pub platform: Platform,
    pub operating_system_version: OperatingSystemVersion,
    pub application_version: ApplicationVersion,
    pub protocol_version: ProtocolVersionNumber,
    pub capabilities: CapabilityList,
    pub maximum_parallel_streams: ParallelStreamCount,
}

wire_object!(DeviceHello);
