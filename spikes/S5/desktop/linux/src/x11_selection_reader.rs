use std::thread::sleep;
use std::time::{Duration, Instant};

use x11rb::connection::Connection;
use x11rb::protocol::Event;
use x11rb::protocol::xproto::{
    Atom, AtomEnum, ConnectionExt, CreateWindowAux, EventMask, Window, WindowClass,
};
use x11rb::rust_connection::RustConnection;
use x11rb::{COPY_DEPTH_FROM_PARENT, CURRENT_TIME, NONE};

use crate::spike_error::SpikeError;
use crate::x11_atoms::{AtomTable, PASSWORD_MANAGER_HINT_TARGET_NAME};

const ANSWER_TIMEOUT: Duration = Duration::from_secs(3);
const ANSWER_CHECK_INTERVAL: Duration = Duration::from_millis(5);
const MAXIMUM_PROPERTY_LENGTH_WORDS: u32 = 1 << 20;

#[derive(bon::Builder)]
pub struct SelectionReader {
    connection: RustConnection,
    atoms: AtomTable,
    window: Window,
}

impl SelectionReader {
    pub fn connect(display: &str) -> Result<Self, SpikeError> {
        let (connection, screen_number) = RustConnection::connect(Some(display))?;
        let atoms = AtomTable::intern(&connection)?;
        let root = connection.setup().roots[screen_number].root;
        let window = connection.generate_id()?;
        connection.create_window(
            COPY_DEPTH_FROM_PARENT,
            window,
            root,
            0,
            0,
            1,
            1,
            0,
            WindowClass::INPUT_OUTPUT,
            0,
            &CreateWindowAux::new().event_mask(EventMask::PROPERTY_CHANGE),
        )?;
        connection.flush()?;
        Ok(Self::builder()
            .connection(connection)
            .atoms(atoms)
            .window(window)
            .build())
    }

    pub fn target_names(&self) -> Result<Vec<String>, SpikeError> {
        let (property_type, bytes) = self.convert(self.atoms.clipboard, self.atoms.targets)?;
        if property_type != u32::from(AtomEnum::ATOM) {
            return Err(SpikeError::SelectionRefused);
        }
        bytes
            .as_chunks::<4>()
            .0
            .iter()
            .map(|chunk| {
                let atom = u32::from_ne_bytes(*chunk);
                let name = self.connection.get_atom_name(atom)?.reply()?.name;
                Ok(String::from_utf8_lossy(&name).into_owned())
            })
            .collect()
    }

    pub fn read_clipboard_text(&self) -> Result<String, SpikeError> {
        let (_, bytes) = self.convert(self.atoms.clipboard, self.atoms.utf8_string)?;
        Ok(String::from_utf8_lossy(&bytes).into_owned())
    }

    pub fn read_clipboard_uri_list(&self) -> Result<Vec<String>, SpikeError> {
        let (_, bytes) = self.convert(self.atoms.clipboard, self.atoms.uri_list)?;
        Ok(String::from_utf8_lossy(&bytes)
            .lines()
            .filter(|line| !line.is_empty() && !line.starts_with('#'))
            .map(str::to_owned)
            .collect())
    }

    pub fn is_marked_secret(&self) -> Result<bool, SpikeError> {
        let names = self.target_names()?;
        Ok(names
            .iter()
            .any(|name| name == PASSWORD_MANAGER_HINT_TARGET_NAME))
    }

    fn convert(&self, selection: Atom, target: Atom) -> Result<(Atom, Vec<u8>), SpikeError> {
        self.connection
            .delete_property(self.window, self.atoms.transfer_property)?;
        self.connection.convert_selection(
            self.window,
            selection,
            target,
            self.atoms.transfer_property,
            CURRENT_TIME,
        )?;
        self.connection.flush()?;
        let deadline = Instant::now() + ANSWER_TIMEOUT;
        loop {
            match self.connection.poll_for_event()? {
                Some(Event::SelectionNotify(notification)) => {
                    if notification.property == NONE {
                        return Err(SpikeError::SelectionRefused);
                    }
                    return self.take_property();
                }
                Some(_) => {}
                None if Instant::now() >= deadline => return Err(SpikeError::SelectionTimeout),
                None => sleep(ANSWER_CHECK_INTERVAL),
            }
        }
    }

    fn take_property(&self) -> Result<(Atom, Vec<u8>), SpikeError> {
        let reply = self
            .connection
            .get_property(
                true,
                self.window,
                self.atoms.transfer_property,
                AtomEnum::ANY,
                0,
                MAXIMUM_PROPERTY_LENGTH_WORDS,
            )?
            .reply()?;
        Ok((reply.type_, reply.value))
    }
}
