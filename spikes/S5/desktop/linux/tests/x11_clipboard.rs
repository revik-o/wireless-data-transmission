mod support;

use std::io::{BufRead, BufReader};
use std::process::Stdio;
use std::time::{Duration, Instant};

use support::PrivateSession;
use tokio_stream::StreamExt;
use wdt_spike_s5_linux::x11_selection_owner::{OfferedTarget, SelectionOwner};
use wdt_spike_s5_linux::x11_selection_reader::SelectionReader;
use wdt_spike_s5_linux::x11_selection_watcher::{SelectionChangeKind, SelectionWatcher};

const WATCHER_BINARY: &str = env!("CARGO_BIN_EXE_s5-x11-clipboard");
const EVENT_WAIT: Duration = Duration::from_secs(5);
const QUIET_PERIOD: Duration = Duration::from_millis(500);
const IDLE_PERIOD: Duration = Duration::from_secs(2);
const MAXIMUM_IDLE_CLOCK_TICKS: u64 = 2;
const MAXIMUM_LATENCY: Duration = Duration::from_millis(250);

fn start_private_x_server() -> (PrivateSession, String) {
    let mut session = PrivateSession::start();
    let host_display = session
        .start_kwin("s5-host", true)
        .expect("kwin offers a private xwayland display");
    let display = session.start_xephyr(&host_display);
    (session, display)
}

fn text_target(text: &str) -> OfferedTarget {
    OfferedTarget {
        target_name: "UTF8_STRING".to_owned(),
        content: text.as_bytes().to_vec(),
    }
}

fn uri_list_target(uris: &[&str]) -> OfferedTarget {
    OfferedTarget {
        target_name: "text/uri-list".to_owned(),
        content: uris
            .iter()
            .map(|uri| format!("{uri}\r\n"))
            .collect::<String>()
            .into_bytes(),
    }
}

fn consumed_clock_ticks(process_identifier: u32) -> u64 {
    let statistics = std::fs::read_to_string(format!("/proc/{process_identifier}/stat")).unwrap();
    let after_name = statistics.rsplit_once(") ").unwrap().1;
    let fields: Vec<&str> = after_name.split(' ').collect();
    fields[11].parse::<u64>().unwrap() + fields[12].parse::<u64>().unwrap()
}

#[tokio::test]
async fn a_change_by_another_client_is_reported_quickly_with_its_text_and_file_list() {
    let (_session, display) = start_private_x_server();
    let mut watcher = SelectionWatcher::start(&display).unwrap();
    let mut changes = watcher.subscribe().unwrap();
    let reader = SelectionReader::connect(&display).unwrap();

    let started = Instant::now();
    let owner = SelectionOwner::claim_clipboard(
        &display,
        vec![
            text_target("copied Привет"),
            uri_list_target(&["file:///data/My%20Files/a.txt", "file:///data/b.txt"]),
        ],
    )
    .unwrap();
    let change = tokio::time::timeout(EVENT_WAIT, changes.next())
        .await
        .unwrap()
        .unwrap();
    let latency = change.observed_at.duration_since(started);

    assert_eq!(change.selection_name, "CLIPBOARD");
    assert_eq!(change.kind, SelectionChangeKind::OwnerChanged);
    assert_eq!(change.owner_window, owner.window());
    assert!(latency < MAXIMUM_LATENCY, "{latency:?}");
    println!("x11 change seen after {latency:?}");
    let target_names = reader.target_names().unwrap();
    assert!(target_names.contains(&"UTF8_STRING".to_owned()));
    assert!(target_names.contains(&"text/uri-list".to_owned()));
    assert_eq!(reader.read_clipboard_text().unwrap(), "copied Привет");
    assert_eq!(
        reader.read_clipboard_uri_list().unwrap(),
        ["file:///data/My%20Files/a.txt", "file:///data/b.txt"]
    );
    assert!(!reader.is_marked_secret().unwrap());
}

#[tokio::test]
async fn reading_the_selection_is_not_a_change_and_a_second_owner_is_a_second_change() {
    let (_session, display) = start_private_x_server();
    let mut watcher = SelectionWatcher::start(&display).unwrap();
    let mut changes = watcher.subscribe().unwrap();
    let reader = SelectionReader::connect(&display).unwrap();
    SelectionOwner::claim_clipboard(&display, vec![text_target("first")]).unwrap();
    tokio::time::timeout(EVENT_WAIT, changes.next())
        .await
        .unwrap()
        .unwrap();

    assert_eq!(reader.read_clipboard_text().unwrap(), "first");
    let silence = tokio::time::timeout(QUIET_PERIOD, changes.next()).await;
    assert!(silence.is_err(), "a read must not look like a change");

    SelectionOwner::claim_clipboard(&display, vec![text_target("second")]).unwrap();
    let second = tokio::time::timeout(EVENT_WAIT, changes.next())
        .await
        .unwrap()
        .unwrap();
    assert_eq!(second.kind, SelectionChangeKind::OwnerChanged);
    assert_eq!(reader.read_clipboard_text().unwrap(), "second");
}

#[tokio::test]
async fn a_selection_with_the_password_manager_hint_is_marked_secret() {
    let (_session, display) = start_private_x_server();
    let reader = SelectionReader::connect(&display).unwrap();
    SelectionOwner::claim_clipboard(
        &display,
        vec![
            text_target("hunter2"),
            OfferedTarget {
                target_name: "x-kde-passwordManagerHint".to_owned(),
                content: b"secret".to_vec(),
            },
        ],
    )
    .unwrap();

    assert!(reader.is_marked_secret().unwrap());
}

#[test]
fn an_idle_watcher_uses_no_processor_time_and_still_sees_a_change() {
    let (session, display) = start_private_x_server();
    let mut watcher = session
        .command(WATCHER_BINARY)
        .args(["watch", display.as_str()])
        .stdout(Stdio::piped())
        .spawn()
        .unwrap();
    let mut output = BufReader::new(watcher.stdout.take().unwrap());
    let mut line = String::new();
    output.read_line(&mut line).unwrap();
    assert_eq!(line.trim(), "ready");

    let ticks_before = consumed_clock_ticks(watcher.id());
    std::thread::sleep(IDLE_PERIOD);
    let idle_ticks = consumed_clock_ticks(watcher.id()) - ticks_before;
    println!("x11 watcher used {idle_ticks} clock ticks in {IDLE_PERIOD:?} idle");
    assert!(idle_ticks <= MAXIMUM_IDLE_CLOCK_TICKS, "{idle_ticks}");

    SelectionOwner::claim_clipboard(&display, vec![text_target("proof alive")]).unwrap();
    line.clear();
    output.read_line(&mut line).unwrap();
    assert!(line.contains("\"text\":\"proof alive\""), "{line}");
    watcher.kill().unwrap();
    watcher.wait().unwrap();
}
