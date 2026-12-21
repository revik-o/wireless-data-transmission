use x11rb::protocol::xproto::{Atom, ConnectionExt};
use x11rb::rust_connection::RustConnection;

use crate::spike_error::SpikeError;

pub const URI_LIST_TARGET_NAME: &str = "text/uri-list";
pub const PASSWORD_MANAGER_HINT_TARGET_NAME: &str = "x-kde-passwordManagerHint";
const TRANSFER_PROPERTY_NAME: &str = "WDT_SPIKE_TRANSFER";

#[derive(Clone, Copy, Debug, bon::Builder)]
pub struct AtomTable {
    pub clipboard: Atom,
    pub primary: Atom,
    pub targets: Atom,
    pub utf8_string: Atom,
    pub uri_list: Atom,
    pub password_manager_hint: Atom,
    pub transfer_property: Atom,
}

impl AtomTable {
    pub fn intern(connection: &RustConnection) -> Result<Self, SpikeError> {
        let intern = |name: &str| -> Result<Atom, SpikeError> {
            Ok(connection
                .intern_atom(false, name.as_bytes())?
                .reply()?
                .atom)
        };
        Ok(Self::builder()
            .clipboard(intern("CLIPBOARD")?)
            .primary(intern("PRIMARY")?)
            .targets(intern("TARGETS")?)
            .utf8_string(intern("UTF8_STRING")?)
            .uri_list(intern(URI_LIST_TARGET_NAME)?)
            .password_manager_hint(intern(PASSWORD_MANAGER_HINT_TARGET_NAME)?)
            .transfer_property(intern(TRANSFER_PROPERTY_NAME)?)
            .build())
    }

    pub fn name_of(&self, atom: Atom) -> &'static str {
        if atom == self.clipboard {
            "CLIPBOARD"
        } else if atom == self.primary {
            "PRIMARY"
        } else {
            "OTHER"
        }
    }
}
