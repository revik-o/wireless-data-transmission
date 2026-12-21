pub const SERVICE_NAME: &str = "org.pipewire.Telephony";
pub const MANAGER_PATH: &str = "/org/pipewire/Telephony";

pub const OFONO_MANAGER_INTERFACE: &str = "org.ofono.Manager";
pub const OBJECT_MANAGER_INTERFACE: &str = "org.freedesktop.DBus.ObjectManager";
pub const PROPERTIES_INTERFACE: &str = "org.freedesktop.DBus.Properties";
pub const AUDIO_GATEWAY_INTERFACE: &str = "org.pipewire.Telephony.AudioGateway1";
pub const CALL_INTERFACE: &str = "org.pipewire.Telephony.Call1";

pub const MODEM_ADDED_SIGNAL: &str = "ModemAdded";
pub const MODEM_REMOVED_SIGNAL: &str = "ModemRemoved";
pub const INTERFACES_ADDED_SIGNAL: &str = "InterfacesAdded";
pub const INTERFACES_REMOVED_SIGNAL: &str = "InterfacesRemoved";
pub const PROPERTIES_CHANGED_SIGNAL: &str = "PropertiesChanged";

pub const STATE_PROPERTY: &str = "State";
pub const LINE_IDENTIFICATION_PROPERTY: &str = "LineIdentification";
pub const NAME_PROPERTY: &str = "Name";

pub const INVALID_STATE_ERROR_NAME: &str = "org.pipewire.Telephony.Error.InvalidState";
pub const INVALID_STATE_ERROR_SUFFIX: &str = "Error.InvalidState";
