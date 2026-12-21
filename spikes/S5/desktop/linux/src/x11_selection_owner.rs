use std::thread;

use x11rb::connection::Connection;
use x11rb::protocol::Event;
use x11rb::protocol::xproto::{
    Atom, AtomEnum, ConnectionExt, CreateWindowAux, EventMask, PropMode, SELECTION_NOTIFY_EVENT,
    SelectionNotifyEvent, SelectionRequestEvent, WindowClass,
};
use x11rb::rust_connection::RustConnection;
use x11rb::wrapper::ConnectionExt as _;
use x11rb::{COPY_DEPTH_FROM_PARENT, CURRENT_TIME, NONE};

use crate::spike_error::SpikeError;
use crate::x11_atoms::AtomTable;

const BITS_PER_BYTE_FORMAT: u8 = 8;

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct OfferedTarget {
    pub target_name: String,
    pub content: Vec<u8>,
}

pub struct SelectionOwner {
    window: u32,
}

impl SelectionOwner {
    pub fn claim_clipboard(
        display: &str,
        offered_targets: Vec<OfferedTarget>,
    ) -> Result<Self, SpikeError> {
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
            &CreateWindowAux::new(),
        )?;
        let mut served = Vec::new();
        for target in offered_targets {
            let atom = connection
                .intern_atom(false, target.target_name.as_bytes())?
                .reply()?
                .atom;
            served.push((atom, target.content));
        }
        connection.set_selection_owner(window, atoms.clipboard, CURRENT_TIME)?;
        connection.flush()?;
        let current_owner = connection
            .get_selection_owner(atoms.clipboard)?
            .reply()?
            .owner;
        if current_owner != window {
            return Err(SpikeError::SelectionRefused);
        }
        thread::spawn(move || Self::serve_requests(&connection, &atoms, &served));
        Ok(Self { window })
    }

    pub fn window(&self) -> u32 {
        self.window
    }

    fn serve_requests(connection: &RustConnection, atoms: &AtomTable, served: &[(Atom, Vec<u8>)]) {
        while let Ok(event) = connection.wait_for_event() {
            match event {
                Event::SelectionRequest(request) => {
                    let answered = Self::answer(connection, atoms, served, &request);
                    if answered.is_err() {
                        break;
                    }
                }
                Event::SelectionClear(_) => break,
                _ => {}
            }
        }
    }

    fn answer(
        connection: &RustConnection,
        atoms: &AtomTable,
        served: &[(Atom, Vec<u8>)],
        request: &SelectionRequestEvent,
    ) -> Result<(), SpikeError> {
        let property = if request.property == NONE {
            request.target
        } else {
            request.property
        };
        let answered_property = if request.target == atoms.targets {
            let mut target_atoms: Vec<Atom> = vec![atoms.targets];
            target_atoms.extend(served.iter().map(|(atom, _)| *atom));
            connection.change_property32(
                PropMode::REPLACE,
                request.requestor,
                property,
                AtomEnum::ATOM,
                &target_atoms,
            )?;
            property
        } else if let Some((_, content)) = served.iter().find(|(atom, _)| *atom == request.target) {
            connection.change_property(
                PropMode::REPLACE,
                request.requestor,
                property,
                request.target,
                BITS_PER_BYTE_FORMAT,
                u32::try_from(content.len()).unwrap_or(u32::MAX),
                content,
            )?;
            property
        } else {
            NONE
        };
        let notification = SelectionNotifyEvent {
            response_type: SELECTION_NOTIFY_EVENT,
            sequence: 0,
            time: request.time,
            requestor: request.requestor,
            selection: request.selection,
            target: request.target,
            property: answered_property,
        };
        connection.send_event(false, request.requestor, EventMask::NO_EVENT, notification)?;
        connection.flush()?;
        Ok(())
    }
}
