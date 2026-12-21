use std::collections::{HashMap, HashSet};

use zbus::OwnedObjectPath;

use crate::call_state::CallState;
use crate::event::{CallSnapshot, TelephonyEvent};
use crate::names::{
    AUDIO_GATEWAY_INTERFACE, CALL_INTERFACE, LINE_IDENTIFICATION_PROPERTY, NAME_PROPERTY,
    STATE_PROPERTY,
};
use crate::observation::{Observation, PropertyMap, text_property};

#[derive(Default)]
pub(crate) struct Tracker {
    audio_gateways: HashSet<OwnedObjectPath>,
    calls: HashMap<OwnedObjectPath, CallState>,
}

impl Tracker {
    pub(crate) fn reset(&mut self) {
        self.audio_gateways.clear();
        self.calls.clear();
    }

    pub(crate) fn apply(&mut self, observation: Observation) -> Vec<TelephonyEvent> {
        match observation {
            Observation::ModemAdded { path } => self.add_audio_gateway(path),
            Observation::ModemRemoved { path } => self.remove_audio_gateway(&path),
            Observation::InterfacesAdded { path, interfaces } => {
                let mut events = Vec::new();
                if interfaces.contains_key(AUDIO_GATEWAY_INTERFACE) {
                    events.extend(self.add_audio_gateway(path.clone()));
                }
                if let Some(properties) = interfaces.get(CALL_INTERFACE) {
                    events.extend(self.add_call(path, properties));
                }
                events
            }
            Observation::InterfacesRemoved { path, interfaces } => {
                let mut events = Vec::new();
                if interfaces.iter().any(|name| name == CALL_INTERFACE) {
                    events.extend(self.remove_call(&path));
                }
                if interfaces
                    .iter()
                    .any(|name| name == AUDIO_GATEWAY_INTERFACE)
                {
                    events.extend(self.remove_audio_gateway(&path));
                }
                events
            }
            Observation::PropertiesChanged {
                path,
                interface,
                properties,
            } => self.change_call(&path, &interface, &properties),
        }
    }

    fn add_audio_gateway(&mut self, path: OwnedObjectPath) -> Vec<TelephonyEvent> {
        if self.audio_gateways.insert(path.clone()) {
            vec![TelephonyEvent::AudioGatewayAdded { path }]
        } else {
            Vec::new()
        }
    }

    fn remove_audio_gateway(&mut self, path: &OwnedObjectPath) -> Vec<TelephonyEvent> {
        if !self.audio_gateways.remove(path) {
            return Vec::new();
        }
        let orphaned = crate::object_paths::sorted(
            self.calls
                .keys()
                .filter(|call_path| crate::object_paths::is_below(path, call_path))
                .cloned()
                .collect(),
        );
        let mut events = Vec::new();
        for call_path in orphaned {
            events.extend(self.remove_call(&call_path));
        }
        events.push(TelephonyEvent::AudioGatewayRemoved { path: path.clone() });
        events
    }

    fn add_call(&mut self, path: OwnedObjectPath, properties: &PropertyMap) -> Vec<TelephonyEvent> {
        if self.calls.contains_key(&path) {
            return Vec::new();
        }
        let state = text_property(properties, STATE_PROPERTY)
            .map(|text| CallState::from_wire(&text))
            .unwrap_or(CallState::Unrecognized(String::new()));
        self.calls.insert(path.clone(), state.clone());
        let call = CallSnapshot::builder()
            .path(path)
            .state(state)
            .line_identification(
                text_property(properties, LINE_IDENTIFICATION_PROPERTY).unwrap_or_default(),
            )
            .maybe_name(text_property(properties, NAME_PROPERTY))
            .build();
        vec![TelephonyEvent::CallAdded { call }]
    }

    fn remove_call(&mut self, path: &OwnedObjectPath) -> Vec<TelephonyEvent> {
        if self.calls.remove(path).is_some() {
            vec![TelephonyEvent::CallRemoved { path: path.clone() }]
        } else {
            Vec::new()
        }
    }

    fn change_call(
        &mut self,
        path: &OwnedObjectPath,
        interface: &str,
        properties: &PropertyMap,
    ) -> Vec<TelephonyEvent> {
        if interface != CALL_INTERFACE {
            return Vec::new();
        }
        let Some(text) = text_property(properties, STATE_PROPERTY) else {
            return Vec::new();
        };
        let Some(known_state) = self.calls.get_mut(path) else {
            return Vec::new();
        };
        let state = CallState::from_wire(&text);
        if *known_state == state {
            return Vec::new();
        }
        *known_state = state.clone();
        vec![TelephonyEvent::CallStateChanged {
            path: path.clone(),
            state,
        }]
    }
}

#[cfg(test)]
mod tests {
    use std::collections::HashMap;

    use zbus::{OwnedObjectPath, OwnedVariant, Variant};

    use super::Tracker;
    use crate::call_state::CallState;
    use crate::event::TelephonyEvent;
    use crate::names::{AUDIO_GATEWAY_INTERFACE, CALL_INTERFACE};
    use crate::observation::{Observation, PropertyMap};

    const AUDIO_GATEWAY_PATH: &str = "/org/pipewire/Telephony/ag0";
    const CALL_PATH: &str = "/org/pipewire/Telephony/ag0/call0";

    fn path(text: &str) -> OwnedObjectPath {
        OwnedObjectPath::try_from(text).expect("valid object path")
    }

    fn text_value(text: &str) -> OwnedVariant {
        OwnedVariant::try_from(Variant::from(text)).expect("string value")
    }

    fn call_properties(state: &str, number: &str) -> PropertyMap {
        HashMap::from([
            ("State".to_owned(), text_value(state)),
            ("LineIdentification".to_owned(), text_value(number)),
        ])
    }

    fn call_added(state: &str) -> Observation {
        Observation::InterfacesAdded {
            path: path(CALL_PATH),
            interfaces: HashMap::from([(
                CALL_INTERFACE.to_owned(),
                call_properties(state, "+380501234567"),
            )]),
        }
    }

    fn audio_gateway_added() -> Observation {
        Observation::InterfacesAdded {
            path: path(AUDIO_GATEWAY_PATH),
            interfaces: HashMap::from([(AUDIO_GATEWAY_INTERFACE.to_owned(), HashMap::new())]),
        }
    }

    #[test]
    fn modem_added_and_interfaces_added_for_one_gateway_report_the_gateway_once() {
        let mut tracker = Tracker::default();
        let first = tracker.apply(Observation::ModemAdded {
            path: path(AUDIO_GATEWAY_PATH),
        });
        let second = tracker.apply(audio_gateway_added());
        assert_eq!(
            first,
            vec![TelephonyEvent::AudioGatewayAdded {
                path: path(AUDIO_GATEWAY_PATH)
            }]
        );
        assert!(second.is_empty());
    }

    #[test]
    fn call_added_carries_line_identification_and_state() {
        let mut tracker = Tracker::default();
        let events = tracker.apply(call_added("incoming"));
        let [TelephonyEvent::CallAdded { call }] = events.as_slice() else {
            panic!("expected one CallAdded, got {events:?}");
        };
        assert_eq!(call.line_identification, "+380501234567");
        assert_eq!(call.state, CallState::Incoming);
    }

    #[test]
    fn property_change_without_a_new_state_value_is_ignored() {
        let mut tracker = Tracker::default();
        tracker.apply(call_added("incoming"));
        let same_state = tracker.apply(Observation::PropertiesChanged {
            path: path(CALL_PATH),
            interface: CALL_INTERFACE.to_owned(),
            properties: call_properties("incoming", "+380501234567"),
        });
        let other_property = tracker.apply(Observation::PropertiesChanged {
            path: path(CALL_PATH),
            interface: CALL_INTERFACE.to_owned(),
            properties: HashMap::from([("Multiparty".to_owned(), text_value("x"))]),
        });
        assert!(same_state.is_empty());
        assert!(other_property.is_empty());
    }

    #[test]
    fn state_change_of_an_unknown_call_is_ignored() {
        let mut tracker = Tracker::default();
        let events = tracker.apply(Observation::PropertiesChanged {
            path: path(CALL_PATH),
            interface: CALL_INTERFACE.to_owned(),
            properties: call_properties("active", "+380501234567"),
        });
        assert!(events.is_empty());
    }

    #[test]
    fn removing_a_gateway_removes_its_calls_first() {
        let mut tracker = Tracker::default();
        tracker.apply(audio_gateway_added());
        tracker.apply(call_added("active"));
        let events = tracker.apply(Observation::ModemRemoved {
            path: path(AUDIO_GATEWAY_PATH),
        });
        assert_eq!(
            events,
            vec![
                TelephonyEvent::CallRemoved {
                    path: path(CALL_PATH)
                },
                TelephonyEvent::AudioGatewayRemoved {
                    path: path(AUDIO_GATEWAY_PATH)
                },
            ]
        );
    }

    #[test]
    fn reset_forgets_everything_so_a_returning_service_reports_the_gateway_again() {
        let mut tracker = Tracker::default();
        tracker.apply(audio_gateway_added());
        tracker.reset();
        assert_eq!(tracker.apply(audio_gateway_added()).len(), 1);
    }
}
