use std::process::ExitCode;

use tokio_stream::StreamExt;
use wdt_spike_s5_linux::clipboard_observation::ClipboardObservation;
use wdt_spike_s5_linux::spike_error::SpikeError;
use wdt_spike_s5_linux::x11_atoms::{PASSWORD_MANAGER_HINT_TARGET_NAME, URI_LIST_TARGET_NAME};
use wdt_spike_s5_linux::x11_selection_owner::{OfferedTarget, SelectionOwner};
use wdt_spike_s5_linux::x11_selection_reader::SelectionReader;
use wdt_spike_s5_linux::x11_selection_watcher::{SelectionChangeKind, SelectionWatcher};

const SECRET_FLAG: &str = "--secret";
const UTF8_TARGET_NAME: &str = "UTF8_STRING";
const SECRET_VALUE: &str = "secret";
const OWNER_WAKE_INTERVAL: std::time::Duration = std::time::Duration::from_secs(3600);

async fn watch(display: &str) -> Result<(), SpikeError> {
    let mut watcher = SelectionWatcher::start(display)?;
    let reader = SelectionReader::connect(display)?;
    let mut changes = watcher.subscribe().ok_or(SpikeError::WorkerStopped)?;
    println!("ready");
    while let Some(change) = changes.next().await {
        let is_new_clipboard_owner = change.selection_name == "CLIPBOARD"
            && change.kind == SelectionChangeKind::OwnerChanged
            && change.owner_window != 0;
        if !is_new_clipboard_owner {
            println!(
                "{{\"selection\":\"{}\",\"ownerWindow\":{}}}",
                change.selection_name, change.owner_window
            );
            continue;
        }
        let target_names = reader.target_names()?;
        let observation = ClipboardObservation::builder()
            .backend("x11".to_owned())
            .selection(change.selection_name.to_owned())
            .uri_list(
                if target_names.iter().any(|name| name == URI_LIST_TARGET_NAME) {
                    reader.read_clipboard_uri_list()?
                } else {
                    Vec::new()
                },
            )
            .maybe_text(
                target_names
                    .iter()
                    .any(|name| name == UTF8_TARGET_NAME)
                    .then(|| reader.read_clipboard_text())
                    .transpose()?,
            )
            .is_marked_secret(
                target_names
                    .iter()
                    .any(|name| name == PASSWORD_MANAGER_HINT_TARGET_NAME),
            )
            .target_names(target_names)
            .build();
        println!("{}", serde_json::to_string(&observation)?);
    }
    Ok(())
}

fn own(display: &str, arguments: &[String]) -> Result<(), SpikeError> {
    let is_secret = arguments.iter().any(|argument| argument == SECRET_FLAG);
    let mut plain = arguments.iter().filter(|argument| *argument != SECRET_FLAG);
    let text = plain.next().cloned().unwrap_or_default();
    let uris: Vec<&String> = plain.collect();
    let mut targets = vec![OfferedTarget {
        target_name: UTF8_TARGET_NAME.to_owned(),
        content: text.into_bytes(),
    }];
    if !uris.is_empty() {
        let content = uris
            .iter()
            .map(|uri| format!("{uri}\r\n"))
            .collect::<String>();
        targets.push(OfferedTarget {
            target_name: URI_LIST_TARGET_NAME.to_owned(),
            content: content.into_bytes(),
        });
    }
    if is_secret {
        targets.push(OfferedTarget {
            target_name: PASSWORD_MANAGER_HINT_TARGET_NAME.to_owned(),
            content: SECRET_VALUE.as_bytes().to_vec(),
        });
    }
    let owner = SelectionOwner::claim_clipboard(display, targets)?;
    println!("owning {}", owner.window());
    loop {
        std::thread::sleep(OWNER_WAKE_INTERVAL);
    }
}

#[tokio::main(flavor = "current_thread")]
async fn main() -> ExitCode {
    let arguments: Vec<String> = std::env::args().skip(1).collect();
    let outcome = match arguments.as_slice() {
        [command, display] if command == "watch" => watch(display).await,
        [command, display, rest @ ..] if command == "own" => own(display, rest),
        _ => {
            eprintln!(
                "usage: s5-x11-clipboard watch <display> | own <display> <text> [uri...] [--secret]"
            );
            return ExitCode::FAILURE;
        }
    };
    match outcome {
        Ok(()) => ExitCode::SUCCESS,
        Err(failure) => {
            eprintln!("{failure}");
            ExitCode::FAILURE
        }
    }
}
