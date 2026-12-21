mod support;

use std::time::{Duration, Instant};

use support::PrivateSession;
use tokio_stream::StreamExt;
use wdt_spike_s5_linux::data_control_owner::{DataControlOwner, OfferedMimeType};
use wdt_spike_s5_linux::data_control_watcher::{
    DataControlWatcher, PASSWORD_MANAGER_HINT_MIME_TYPE, SelectionKind, TEXT_MIME_TYPE,
    URI_LIST_MIME_TYPE,
};
use wdt_spike_s5_linux::spike_error::SpikeError;
use wdt_spike_s5_linux::wayland_session::{
    EXT_DATA_CONTROL_INTERFACE, WLR_DATA_CONTROL_INTERFACE, list_globals,
};

const SOCKET_NAME: &str = "s5-test";
const EVENT_WAIT: Duration = Duration::from_secs(5);
const QUIET_PERIOD: Duration = Duration::from_millis(500);
const MAXIMUM_LATENCY: Duration = Duration::from_millis(500);

fn start_private_compositor() -> (PrivateSession, std::path::PathBuf) {
    let mut session = PrivateSession::start();
    session.start_kwin(SOCKET_NAME, false);
    let socket = session.runtime_directory().join(SOCKET_NAME);
    (session, socket)
}

fn text_offer(text: &str) -> OfferedMimeType {
    OfferedMimeType {
        mime_type: TEXT_MIME_TYPE.to_owned(),
        content: text.as_bytes().to_vec(),
    }
}

#[test]
fn the_compositor_offers_the_wlr_data_control_protocol_and_reports_its_version() {
    let (_session, socket) = start_private_compositor();

    let globals = list_globals(&socket).unwrap();

    let wlr = globals
        .iter()
        .find(|offered| offered.interface_name == WLR_DATA_CONTROL_INTERFACE)
        .expect("zwlr_data_control_manager_v1");
    let has_ext = globals
        .iter()
        .any(|offered| offered.interface_name == EXT_DATA_CONTROL_INTERFACE);
    println!(
        "kwin offers {} version {}, ext_data_control: {has_ext}",
        wlr.interface_name, wlr.version
    );
    assert!(wlr.version >= 1);
}

#[tokio::test]
async fn a_change_by_another_client_is_seen_without_any_window_having_focus() {
    let (_session, socket) = start_private_compositor();
    let mut watcher = DataControlWatcher::start(socket.clone()).unwrap();
    let mut changes = watcher.subscribe().unwrap();

    let started = Instant::now();
    DataControlOwner::claim_clipboard(
        socket,
        vec![
            text_offer("copied Привет"),
            OfferedMimeType {
                mime_type: URI_LIST_MIME_TYPE.to_owned(),
                content: b"file:///data/My%20Files/a.txt\r\nfile:///data/b.txt\r\n".to_vec(),
            },
        ],
    )
    .unwrap();
    let change = tokio::time::timeout(EVENT_WAIT, changes.next())
        .await
        .unwrap()
        .unwrap();
    let latency = change.observed_at.duration_since(started);

    assert_eq!(change.selection_kind, SelectionKind::Clipboard);
    assert_eq!(change.text.as_deref(), Some("copied Привет"));
    assert_eq!(
        change.uri_list,
        ["file:///data/My%20Files/a.txt", "file:///data/b.txt"]
    );
    assert!(!change.is_marked_secret());
    assert!(latency < MAXIMUM_LATENCY, "{latency:?}");
    println!("wayland change seen after {latency:?}");
}

#[tokio::test]
async fn a_second_owner_is_a_second_change_and_silence_means_no_change() {
    let (_session, socket) = start_private_compositor();
    let mut watcher = DataControlWatcher::start(socket.clone()).unwrap();
    let mut changes = watcher.subscribe().unwrap();
    DataControlOwner::claim_clipboard(socket.clone(), vec![text_offer("first")]).unwrap();
    let first = tokio::time::timeout(EVENT_WAIT, changes.next())
        .await
        .unwrap()
        .unwrap();
    assert_eq!(first.text.as_deref(), Some("first"));

    let silence = tokio::time::timeout(QUIET_PERIOD, changes.next()).await;
    assert!(silence.is_err(), "no change without a new owner");

    DataControlOwner::claim_clipboard(socket, vec![text_offer("second")]).unwrap();
    let second = tokio::time::timeout(EVENT_WAIT, changes.next())
        .await
        .unwrap()
        .unwrap();
    assert_eq!(second.text.as_deref(), Some("second"));
}

#[tokio::test]
async fn a_selection_with_the_password_manager_hint_is_marked_secret() {
    let (_session, socket) = start_private_compositor();
    let mut watcher = DataControlWatcher::start(socket.clone()).unwrap();
    let mut changes = watcher.subscribe().unwrap();

    DataControlOwner::claim_clipboard(
        socket,
        vec![
            text_offer("hunter2"),
            OfferedMimeType {
                mime_type: PASSWORD_MANAGER_HINT_MIME_TYPE.to_owned(),
                content: b"secret".to_vec(),
            },
        ],
    )
    .unwrap();
    let change = tokio::time::timeout(EVENT_WAIT, changes.next())
        .await
        .unwrap()
        .unwrap();

    assert!(change.is_marked_secret());
    assert!(
        change
            .mime_types
            .contains(&PASSWORD_MANAGER_HINT_MIME_TYPE.to_owned())
    );
}

#[test]
fn watching_a_socket_that_does_not_exist_fails_with_an_input_output_error() {
    let missing = std::env::temp_dir().join("s5-no-such-socket");

    let outcome = DataControlWatcher::start(missing);

    assert!(matches!(outcome, Err(SpikeError::Io(_))));
}
