use std::os::unix::net::UnixStream;
use std::path::Path;

use wayland_client::globals::{GlobalList, GlobalListContents, registry_queue_init};
use wayland_client::protocol::wl_registry::WlRegistry;
use wayland_client::protocol::wl_seat::WlSeat;
use wayland_client::{Connection, Dispatch, EventQueue, QueueHandle};
use wayland_protocols_wlr::data_control::v1::client::zwlr_data_control_manager_v1::ZwlrDataControlManagerV1;

use crate::spike_error::SpikeError;

pub const WLR_DATA_CONTROL_INTERFACE: &str = "zwlr_data_control_manager_v1";
pub const EXT_DATA_CONTROL_INTERFACE: &str = "ext_data_control_manager_v1";
const MAXIMUM_MANAGER_VERSION: u32 = 2;
const SEAT_VERSION: u32 = 1;

#[derive(Clone, Debug, PartialEq, Eq, serde::Serialize)]
#[serde(rename_all = "camelCase")]
pub struct OfferedGlobal {
    pub interface_name: String,
    pub version: u32,
}

#[derive(bon::Builder)]
pub struct BoundSession<State> {
    pub connection: Connection,
    pub queue: EventQueue<State>,
    pub manager: ZwlrDataControlManagerV1,
    pub seat: WlSeat,
}

pub fn connect(socket: &Path) -> Result<Connection, SpikeError> {
    Ok(Connection::from_socket(UnixStream::connect(socket)?)?)
}

pub fn list_globals(socket: &Path) -> Result<Vec<OfferedGlobal>, SpikeError> {
    struct Listing;
    impl Dispatch<WlRegistry, GlobalListContents> for Listing {
        fn event(
            _state: &mut Self,
            _registry: &WlRegistry,
            _event: <WlRegistry as wayland_client::Proxy>::Event,
            _data: &GlobalListContents,
            _connection: &Connection,
            _queue: &QueueHandle<Self>,
        ) {
        }
    }
    let connection = connect(socket)?;
    let (globals, _queue) = registry_queue_init::<Listing>(&connection)?;
    Ok(offered_globals(&globals))
}

fn offered_globals(globals: &GlobalList) -> Vec<OfferedGlobal> {
    globals.contents().with_list(|list| {
        list.iter()
            .map(|global| OfferedGlobal {
                interface_name: global.interface.clone(),
                version: global.version,
            })
            .collect()
    })
}

pub fn bind_data_control<State>(socket: &Path) -> Result<BoundSession<State>, SpikeError>
where
    State: Dispatch<WlRegistry, GlobalListContents>
        + Dispatch<WlSeat, ()>
        + Dispatch<ZwlrDataControlManagerV1, ()>
        + 'static,
{
    let connection = connect(socket)?;
    let (globals, queue) = registry_queue_init::<State>(&connection)?;
    let queue_handle = queue.handle();
    let manager = globals
        .bind::<ZwlrDataControlManagerV1, _, _>(&queue_handle, 1..=MAXIMUM_MANAGER_VERSION, ())
        .map_err(|_| SpikeError::NoDataControlProtocol)?;
    let seat = globals
        .bind::<WlSeat, _, _>(&queue_handle, 1..=SEAT_VERSION, ())
        .map_err(|_| SpikeError::NoSeat)?;
    Ok(BoundSession::builder()
        .connection(connection)
        .queue(queue)
        .manager(manager)
        .seat(seat)
        .build())
}
