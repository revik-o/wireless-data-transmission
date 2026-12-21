use std::thread;
use std::time::Instant;

use tokio::sync::mpsc;
use tokio_stream::Stream;
use tokio_stream::wrappers::ReceiverStream;
use x11rb::COPY_DEPTH_FROM_PARENT;
use x11rb::connection::Connection;
use x11rb::protocol::Event;
use x11rb::protocol::xfixes::{self, ConnectionExt as _, SelectionEventMask};
use x11rb::protocol::xproto::{ConnectionExt as _, CreateWindowAux, WindowClass};
use x11rb::rust_connection::RustConnection;

use crate::spike_error::SpikeError;
use crate::x11_atoms::AtomTable;

const CHANGE_BUFFER_CAPACITY: usize = 64;
const XFIXES_MAJOR_VERSION: u32 = 5;
const XFIXES_MINOR_VERSION: u32 = 0;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SelectionChangeKind {
    OwnerChanged,
    OwnerWindowDestroyed,
    OwnerClientClosed,
}

#[derive(Clone, Debug, bon::Builder)]
pub struct SelectionChange {
    pub selection_name: &'static str,
    pub owner_window: u32,
    pub kind: SelectionChangeKind,
    pub observed_at: Instant,
}

pub struct SelectionWatcher {
    changes: Option<mpsc::Receiver<SelectionChange>>,
}

impl SelectionWatcher {
    pub fn start(display: &str) -> Result<Self, SpikeError> {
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
            WindowClass::INPUT_ONLY,
            0,
            &CreateWindowAux::new(),
        )?;
        let version = connection
            .xfixes_query_version(XFIXES_MAJOR_VERSION, XFIXES_MINOR_VERSION)?
            .reply()?;
        if version.major_version < XFIXES_MAJOR_VERSION {
            return Err(SpikeError::MissingXFixes);
        }
        let mask = SelectionEventMask::SET_SELECTION_OWNER
            | SelectionEventMask::SELECTION_WINDOW_DESTROY
            | SelectionEventMask::SELECTION_CLIENT_CLOSE;
        for selection in [atoms.clipboard, atoms.primary] {
            connection.xfixes_select_selection_input(window, selection, mask)?;
        }
        connection.flush()?;
        let (sender, changes) = mpsc::channel(CHANGE_BUFFER_CAPACITY);
        thread::spawn(move || Self::forward_events(&connection, &atoms, &sender));
        Ok(Self {
            changes: Some(changes),
        })
    }

    pub fn subscribe(&mut self) -> Option<impl Stream<Item = SelectionChange> + use<>> {
        self.changes.take().map(ReceiverStream::new)
    }

    fn forward_events(
        connection: &RustConnection,
        atoms: &AtomTable,
        sender: &mpsc::Sender<SelectionChange>,
    ) {
        while let Ok(event) = connection.wait_for_event() {
            let Event::XfixesSelectionNotify(notification) = event else {
                continue;
            };
            let kind = match notification.subtype {
                xfixes::SelectionEvent::SET_SELECTION_OWNER => SelectionChangeKind::OwnerChanged,
                xfixes::SelectionEvent::SELECTION_WINDOW_DESTROY => {
                    SelectionChangeKind::OwnerWindowDestroyed
                }
                _ => SelectionChangeKind::OwnerClientClosed,
            };
            let change = SelectionChange::builder()
                .selection_name(atoms.name_of(notification.selection))
                .owner_window(notification.owner)
                .kind(kind)
                .observed_at(Instant::now())
                .build();
            if sender.blocking_send(change).is_err() {
                break;
            }
        }
    }
}
