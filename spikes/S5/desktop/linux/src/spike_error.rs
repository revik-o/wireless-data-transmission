use std::io;
use std::path::PathBuf;

#[derive(Debug, thiserror::Error)]
pub enum SpikeError {
    #[error("the first argument must be --send")]
    MissingSendFlag,
    #[error("unknown flag {0}")]
    UnknownFlag(String),
    #[error("an empty path argument")]
    EmptyPathArgument,
    #[error("unsupported location {0}")]
    UnsupportedLocation(String),
    #[error("malformed file location {0}")]
    MalformedFileLocation(String),
    #[error("no path was offered")]
    NoPathOffered,
    #[error("the environment variable {0} is not set")]
    MissingEnvironmentVariable(&'static str),
    #[error("refusing to write outside a private folder: {0}")]
    RefusedLocation(PathBuf),
    #[error("input or output failure: {0}")]
    Io(#[from] io::Error),
    #[error("json failure: {0}")]
    Json(#[from] serde_json::Error),
    #[error("d-bus failure: {0}")]
    Bus(#[from] zbus::Error),
    #[error("x11 connection failure: {0}")]
    X11Connect(#[from] x11rb::errors::ConnectError),
    #[error("x11 connection failure: {0}")]
    X11Connection(#[from] x11rb::errors::ConnectionError),
    #[error("x11 reply failure: {0}")]
    X11Reply(#[from] x11rb::errors::ReplyError),
    #[error("x11 identifier failure: {0}")]
    X11Identifier(#[from] x11rb::errors::ReplyOrIdError),
    #[error("wayland connection failure: {0}")]
    WaylandConnect(#[from] wayland_client::ConnectError),
    #[error("wayland global failure: {0}")]
    WaylandGlobal(#[from] wayland_client::globals::GlobalError),
    #[error("wayland bind failure: {0}")]
    WaylandBind(#[from] wayland_client::globals::BindError),
    #[error("wayland dispatch failure: {0}")]
    WaylandDispatch(#[from] wayland_client::DispatchError),
    #[error("wayland socket failure: {0}")]
    WaylandBackend(#[from] wayland_client::backend::WaylandError),
    #[error("the selection owner did not answer in time")]
    SelectionTimeout,
    #[error("the selection owner refused the target")]
    SelectionRefused,
    #[error("the X server has no XFixes extension")]
    MissingXFixes,
    #[error("the worker thread stopped before it was ready")]
    WorkerStopped,
    #[error("the compositor offers no data control protocol")]
    NoDataControlProtocol,
    #[error("the compositor offers no seat")]
    NoSeat,
}
