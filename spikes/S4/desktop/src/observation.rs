use std::collections::HashMap;

use zbus::Message;
use zbus::{OwnedObjectPath, OwnedVariant};

use crate::names::{
    INTERFACES_ADDED_SIGNAL, INTERFACES_REMOVED_SIGNAL, MODEM_ADDED_SIGNAL, MODEM_REMOVED_SIGNAL,
    OBJECT_MANAGER_INTERFACE, OFONO_MANAGER_INTERFACE, PROPERTIES_CHANGED_SIGNAL,
    PROPERTIES_INTERFACE,
};

pub(crate) type PropertyMap = HashMap<String, OwnedVariant>;

#[derive(Debug)]
pub(crate) enum Observation {
    ModemAdded {
        path: OwnedObjectPath,
    },
    ModemRemoved {
        path: OwnedObjectPath,
    },
    InterfacesAdded {
        path: OwnedObjectPath,
        interfaces: HashMap<String, PropertyMap>,
    },
    InterfacesRemoved {
        path: OwnedObjectPath,
        interfaces: Vec<String>,
    },
    PropertiesChanged {
        path: OwnedObjectPath,
        interface: String,
        properties: PropertyMap,
    },
}

impl Observation {
    pub(crate) fn from_signal(message: &Message) -> Option<Self> {
        let header = message.header();
        let interface = header.interface()?.as_str();
        let member = header.member()?.as_str();
        let path = OwnedObjectPath::from(header.path()?.to_owned());
        let body = message.body();
        match (interface, member) {
            (OFONO_MANAGER_INTERFACE, MODEM_ADDED_SIGNAL) => {
                let (modem_path, _properties) =
                    body.deserialize::<(OwnedObjectPath, PropertyMap)>().ok()?;
                Some(Self::ModemAdded { path: modem_path })
            }
            (OFONO_MANAGER_INTERFACE, MODEM_REMOVED_SIGNAL) => {
                let (modem_path,) = body.deserialize::<(OwnedObjectPath,)>().ok()?;
                Some(Self::ModemRemoved { path: modem_path })
            }
            (OBJECT_MANAGER_INTERFACE, INTERFACES_ADDED_SIGNAL) => {
                let (object_path, interfaces) = body
                    .deserialize::<(OwnedObjectPath, HashMap<String, PropertyMap>)>()
                    .ok()?;
                Some(Self::InterfacesAdded {
                    path: object_path,
                    interfaces,
                })
            }
            (OBJECT_MANAGER_INTERFACE, INTERFACES_REMOVED_SIGNAL) => {
                let (object_path, interfaces) =
                    body.deserialize::<(OwnedObjectPath, Vec<String>)>().ok()?;
                Some(Self::InterfacesRemoved {
                    path: object_path,
                    interfaces,
                })
            }
            (PROPERTIES_INTERFACE, PROPERTIES_CHANGED_SIGNAL) => {
                let (changed_interface, properties, _invalidated) = body
                    .deserialize::<(String, PropertyMap, Vec<String>)>()
                    .ok()?;
                Some(Self::PropertiesChanged {
                    path,
                    interface: changed_interface,
                    properties,
                })
            }
            _ => None,
        }
    }
}

pub(crate) fn text_property(properties: &PropertyMap, name: &str) -> Option<String> {
    let value = properties.get(name)?;
    <&str>::try_from(&**value).ok().map(str::to_owned)
}
