use std::process::ExitCode;
use std::thread::sleep;
use std::time::Duration;

use wayland_client::globals::{GlobalListContents, registry_queue_init};
use wayland_client::protocol::wl_registry::WlRegistry;
use wayland_client::{Connection, Dispatch, QueueHandle};
use wayland_protocols_plasma::fake_input::client::org_kde_kwin_fake_input::OrgKdeKwinFakeInput;

#[derive(Debug, thiserror::Error)]
enum FakeInputError {
    #[error("cannot connect to the compositor: {0}")]
    Connect(#[from] wayland_client::ConnectError),
    #[error("registry failure: {0}")]
    Registry(#[from] wayland_client::globals::GlobalError),
    #[error("dispatch failure: {0}")]
    Dispatch(#[from] wayland_client::DispatchError),
    #[error("connection failure: {0}")]
    Backend(#[from] wayland_client::backend::WaylandError),
    #[error("bad script: {0}")]
    Script(String),
}

struct Listener;

impl Dispatch<WlRegistry, GlobalListContents> for Listener {
    fn event(
        _state: &mut Listener,
        _proxy: &WlRegistry,
        _event: <WlRegistry as wayland_client::Proxy>::Event,
        _data: &GlobalListContents,
        _connection: &Connection,
        _queue: &QueueHandle<Listener>,
    ) {
    }
}

impl Dispatch<OrgKdeKwinFakeInput, ()> for Listener {
    fn event(
        _state: &mut Listener,
        _proxy: &OrgKdeKwinFakeInput,
        _event: <OrgKdeKwinFakeInput as wayland_client::Proxy>::Event,
        _data: &(),
        _connection: &Connection,
        _queue: &QueueHandle<Listener>,
    ) {
    }
}

fn number(tokens: &mut std::slice::Iter<'_, String>) -> Result<f64, FakeInputError> {
    tokens
        .next()
        .and_then(|token| token.parse::<f64>().ok())
        .ok_or_else(|| FakeInputError::Script("a number is missing".to_string()))
}

fn run(script: &[String]) -> Result<(), FakeInputError> {
    let connection = Connection::connect_to_env()?;
    let (globals, mut queue) = registry_queue_init::<Listener>(&connection)?;
    let handle = queue.handle();
    let input: OrgKdeKwinFakeInput = globals
        .bind(&handle, 1..=5, ())
        .map_err(|failure| FakeInputError::Script(failure.to_string()))?;
    input.authenticate(
        "s6-fake-input".to_string(),
        "window chrome measurement".to_string(),
    );
    connection.flush()?;
    let mut state = Listener;
    queue.roundtrip(&mut state)?;
    let mut tokens = script.iter();
    while let Some(token) = tokens.next() {
        match token.as_str() {
            "move" => {
                let horizontal = number(&mut tokens)?;
                let vertical = number(&mut tokens)?;
                input.pointer_motion_absolute(horizontal, vertical);
            }
            "press" => input.button(number(&mut tokens)? as u32, 1),
            "release" => input.button(number(&mut tokens)? as u32, 0),
            "key-down" => input.keyboard_key(number(&mut tokens)? as u32, 1),
            "key-up" => input.keyboard_key(number(&mut tokens)? as u32, 0),
            "sleep" => {
                connection.flush()?;
                sleep(Duration::from_millis(number(&mut tokens)? as u64));
            }
            other => return Err(FakeInputError::Script(format!("unknown step {other}"))),
        }
        connection.flush()?;
    }
    queue.roundtrip(&mut state)?;
    Ok(())
}

fn main() -> ExitCode {
    let script: Vec<String> = std::env::args().skip(1).collect();
    match run(&script) {
        Ok(()) => ExitCode::SUCCESS,
        Err(failure) => {
            eprintln!("{failure}");
            ExitCode::FAILURE
        }
    }
}
