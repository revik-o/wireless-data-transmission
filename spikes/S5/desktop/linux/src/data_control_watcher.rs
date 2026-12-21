use std::collections::HashMap;
use std::io::Read;
use std::os::fd::AsFd;
use std::path::{Path, PathBuf};
use std::thread;
use std::time::{Duration, Instant};

use tokio::sync::mpsc;
use tokio_stream::Stream;
use tokio_stream::wrappers::ReceiverStream;
use wayland_client::globals::GlobalListContents;
use wayland_client::protocol::wl_registry::WlRegistry;
use wayland_client::protocol::wl_seat::WlSeat;
use wayland_client::{Connection, Dispatch, Proxy, QueueHandle, event_created_child};
use wayland_protocols_wlr::data_control::v1::client::zwlr_data_control_device_v1::{
    self, ZwlrDataControlDeviceV1,
};
use wayland_protocols_wlr::data_control::v1::client::zwlr_data_control_manager_v1::ZwlrDataControlManagerV1;
use wayland_protocols_wlr::data_control::v1::client::zwlr_data_control_offer_v1::{
    self, ZwlrDataControlOfferV1,
};

use crate::spike_error::SpikeError;
use crate::wayland_session::bind_data_control;

pub const TEXT_MIME_TYPE: &str = "text/plain;charset=utf-8";
pub const URI_LIST_MIME_TYPE: &str = "text/uri-list";
pub const PASSWORD_MANAGER_HINT_MIME_TYPE: &str = "x-kde-passwordManagerHint";
const CHANGE_BUFFER_CAPACITY: usize = 64;
const CONTENT_READ_TIMEOUT: Duration = Duration::from_secs(3);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SelectionKind {
    Clipboard,
    Primary,
}

#[derive(Clone, Debug, bon::Builder)]
pub struct ClipboardChange {
    pub selection_kind: SelectionKind,
    pub mime_types: Vec<String>,
    pub text: Option<String>,
    pub uri_list: Vec<String>,
    pub hint_value: Option<String>,
    pub observed_at: Instant,
}

impl ClipboardChange {
    pub fn is_marked_secret(&self) -> bool {
        self.hint_value.as_deref() == Some("secret")
    }
}

pub struct DataControlWatcher {
    changes: Option<mpsc::Receiver<ClipboardChange>>,
}

struct WatcherState {
    offered_mime_types: HashMap<wayland_client::backend::ObjectId, Vec<String>>,
    sender: mpsc::Sender<ClipboardChange>,
}

impl DataControlWatcher {
    pub fn start(socket: PathBuf) -> Result<Self, SpikeError> {
        let (sender, changes) = mpsc::channel(CHANGE_BUFFER_CAPACITY);
        let (ready_sender, ready_receiver) = std::sync::mpsc::channel();
        thread::spawn(move || {
            let outcome = Self::run(&socket, sender, &ready_sender);
            let _ = ready_sender.send(outcome);
        });
        match ready_receiver.recv() {
            Ok(Ok(())) => Ok(Self {
                changes: Some(changes),
            }),
            Ok(Err(failure)) => Err(failure),
            Err(_) => Err(SpikeError::WorkerStopped),
        }
    }

    pub fn subscribe(&mut self) -> Option<impl Stream<Item = ClipboardChange> + use<>> {
        self.changes.take().map(ReceiverStream::new)
    }

    fn run(
        socket: &Path,
        sender: mpsc::Sender<ClipboardChange>,
        ready_sender: &std::sync::mpsc::Sender<Result<(), SpikeError>>,
    ) -> Result<(), SpikeError> {
        let mut state = WatcherState {
            offered_mime_types: HashMap::new(),
            sender,
        };
        let mut session = bind_data_control::<WatcherState>(socket)?;
        let queue_handle = session.queue.handle();
        let _device = session
            .manager
            .get_data_device(&session.seat, &queue_handle, ());
        session.queue.roundtrip(&mut state)?;
        let _ = ready_sender.send(Ok(()));
        loop {
            session.queue.blocking_dispatch(&mut state)?;
        }
    }
}

impl WatcherState {
    fn announce(
        &mut self,
        connection: &Connection,
        selection_kind: SelectionKind,
        offer: Option<ZwlrDataControlOfferV1>,
    ) {
        let Some(offer) = offer else {
            return;
        };
        let mime_types = self
            .offered_mime_types
            .remove(&offer.id())
            .unwrap_or_default();
        let mut pending = Vec::new();
        let mut write_ends = Vec::new();
        for wanted in [
            TEXT_MIME_TYPE,
            URI_LIST_MIME_TYPE,
            PASSWORD_MANAGER_HINT_MIME_TYPE,
        ] {
            if !mime_types.iter().any(|offered| offered == wanted) {
                continue;
            }
            let Ok((reader, writer)) = std::io::pipe() else {
                continue;
            };
            offer.receive(wanted.to_owned(), writer.as_fd());
            write_ends.push(writer);
            pending.push((wanted, reader));
        }
        let _ = connection.flush();
        drop(write_ends);
        offer.destroy();
        let sender = self.sender.clone();
        thread::spawn(move || {
            let mut contents: HashMap<&str, String> = HashMap::new();
            for (mime_type, mut reader) in pending {
                let (done_sender, done_receiver) = std::sync::mpsc::channel();
                thread::spawn(move || {
                    let mut bytes = Vec::new();
                    let _ = reader.read_to_end(&mut bytes);
                    let _ = done_sender.send(bytes);
                });
                if let Ok(bytes) = done_receiver.recv_timeout(CONTENT_READ_TIMEOUT) {
                    contents.insert(mime_type, String::from_utf8_lossy(&bytes).into_owned());
                }
            }
            let uri_list = contents
                .get(URI_LIST_MIME_TYPE)
                .map(|list| {
                    list.lines()
                        .filter(|line| !line.is_empty() && !line.starts_with('#'))
                        .map(str::to_owned)
                        .collect()
                })
                .unwrap_or_default();
            let change = ClipboardChange::builder()
                .selection_kind(selection_kind)
                .mime_types(mime_types)
                .maybe_text(contents.remove(TEXT_MIME_TYPE))
                .uri_list(uri_list)
                .maybe_hint_value(contents.remove(PASSWORD_MANAGER_HINT_MIME_TYPE))
                .observed_at(Instant::now())
                .build();
            let _ = sender.blocking_send(change);
        });
    }
}

impl Dispatch<WlRegistry, GlobalListContents> for WatcherState {
    fn event(
        _state: &mut Self,
        _registry: &WlRegistry,
        _event: <WlRegistry as Proxy>::Event,
        _data: &GlobalListContents,
        _connection: &Connection,
        _queue: &QueueHandle<Self>,
    ) {
    }
}

impl Dispatch<WlSeat, ()> for WatcherState {
    fn event(
        _state: &mut Self,
        _seat: &WlSeat,
        _event: <WlSeat as Proxy>::Event,
        _data: &(),
        _connection: &Connection,
        _queue: &QueueHandle<Self>,
    ) {
    }
}

impl Dispatch<ZwlrDataControlManagerV1, ()> for WatcherState {
    fn event(
        _state: &mut Self,
        _manager: &ZwlrDataControlManagerV1,
        _event: <ZwlrDataControlManagerV1 as Proxy>::Event,
        _data: &(),
        _connection: &Connection,
        _queue: &QueueHandle<Self>,
    ) {
    }
}

impl Dispatch<ZwlrDataControlDeviceV1, ()> for WatcherState {
    fn event(
        state: &mut Self,
        _device: &ZwlrDataControlDeviceV1,
        event: zwlr_data_control_device_v1::Event,
        _data: &(),
        connection: &Connection,
        _queue: &QueueHandle<Self>,
    ) {
        match event {
            zwlr_data_control_device_v1::Event::DataOffer { id } => {
                state.offered_mime_types.insert(id.id(), Vec::new());
            }
            zwlr_data_control_device_v1::Event::Selection { id } => {
                state.announce(connection, SelectionKind::Clipboard, id);
            }
            zwlr_data_control_device_v1::Event::PrimarySelection { id } => {
                state.announce(connection, SelectionKind::Primary, id);
            }
            _ => {}
        }
    }

    event_created_child!(WatcherState, ZwlrDataControlDeviceV1, [
        zwlr_data_control_device_v1::EVT_DATA_OFFER_OPCODE => (ZwlrDataControlOfferV1, ())
    ]);
}

impl Dispatch<ZwlrDataControlOfferV1, ()> for WatcherState {
    fn event(
        state: &mut Self,
        offer: &ZwlrDataControlOfferV1,
        event: zwlr_data_control_offer_v1::Event,
        _data: &(),
        _connection: &Connection,
        _queue: &QueueHandle<Self>,
    ) {
        if let zwlr_data_control_offer_v1::Event::Offer { mime_type } = event {
            state
                .offered_mime_types
                .entry(offer.id())
                .or_default()
                .push(mime_type);
        }
    }
}
