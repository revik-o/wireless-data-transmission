use std::fs::File;
use std::io::Write;
use std::os::fd::OwnedFd;
use std::path::{Path, PathBuf};
use std::thread;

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
use wayland_protocols_wlr::data_control::v1::client::zwlr_data_control_source_v1::{
    self, ZwlrDataControlSourceV1,
};

use crate::spike_error::SpikeError;
use crate::wayland_session::bind_data_control;

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct OfferedMimeType {
    pub mime_type: String,
    pub content: Vec<u8>,
}

struct OwnerState {
    offered: Vec<OfferedMimeType>,
    has_been_replaced: bool,
}

pub struct DataControlOwner;

impl DataControlOwner {
    pub fn claim_clipboard(
        socket: PathBuf,
        offered: Vec<OfferedMimeType>,
    ) -> Result<Self, SpikeError> {
        let (ready_sender, ready_receiver) = std::sync::mpsc::channel();
        thread::spawn(move || {
            let outcome = Self::serve(&socket, offered, &ready_sender);
            let _ = ready_sender.send(outcome);
        });
        match ready_receiver.recv() {
            Ok(Ok(())) => Ok(Self),
            Ok(Err(failure)) => Err(failure),
            Err(_) => Err(SpikeError::WorkerStopped),
        }
    }

    fn serve(
        socket: &Path,
        offered: Vec<OfferedMimeType>,
        ready_sender: &std::sync::mpsc::Sender<Result<(), SpikeError>>,
    ) -> Result<(), SpikeError> {
        let mut state = OwnerState {
            offered,
            has_been_replaced: false,
        };
        let mut session = bind_data_control::<OwnerState>(socket)?;
        let queue_handle = session.queue.handle();
        let device = session
            .manager
            .get_data_device(&session.seat, &queue_handle, ());
        let source = session.manager.create_data_source(&queue_handle, ());
        for entry in &state.offered {
            source.offer(entry.mime_type.clone());
        }
        device.set_selection(Some(&source));
        session.queue.roundtrip(&mut state)?;
        let _ = ready_sender.send(Ok(()));
        while !state.has_been_replaced {
            session.queue.blocking_dispatch(&mut state)?;
        }
        Ok(())
    }
}

impl Dispatch<WlRegistry, GlobalListContents> for OwnerState {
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

impl Dispatch<WlSeat, ()> for OwnerState {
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

impl Dispatch<ZwlrDataControlManagerV1, ()> for OwnerState {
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

impl Dispatch<ZwlrDataControlDeviceV1, ()> for OwnerState {
    fn event(
        _state: &mut Self,
        _device: &ZwlrDataControlDeviceV1,
        _event: <ZwlrDataControlDeviceV1 as Proxy>::Event,
        _data: &(),
        _connection: &Connection,
        _queue: &QueueHandle<Self>,
    ) {
    }

    event_created_child!(OwnerState, ZwlrDataControlDeviceV1, [
        zwlr_data_control_device_v1::EVT_DATA_OFFER_OPCODE => (ZwlrDataControlOfferV1, ())
    ]);
}

impl Dispatch<ZwlrDataControlOfferV1, ()> for OwnerState {
    fn event(
        _state: &mut Self,
        _offer: &ZwlrDataControlOfferV1,
        _event: zwlr_data_control_offer_v1::Event,
        _data: &(),
        _connection: &Connection,
        _queue: &QueueHandle<Self>,
    ) {
    }
}

impl Dispatch<ZwlrDataControlSourceV1, ()> for OwnerState {
    fn event(
        state: &mut Self,
        _source: &ZwlrDataControlSourceV1,
        event: zwlr_data_control_source_v1::Event,
        _data: &(),
        _connection: &Connection,
        _queue: &QueueHandle<Self>,
    ) {
        match event {
            zwlr_data_control_source_v1::Event::Send { mime_type, fd } => {
                let content = state
                    .offered
                    .iter()
                    .find(|entry| entry.mime_type == mime_type)
                    .map(|entry| entry.content.clone())
                    .unwrap_or_default();
                let descriptor: OwnedFd = fd;
                let mut file = File::from(descriptor);
                let _ = file.write_all(&content);
            }
            zwlr_data_control_source_v1::Event::Cancelled => state.has_been_replaced = true,
            _ => {}
        }
    }
}
