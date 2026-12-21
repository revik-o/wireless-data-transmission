use std::path::PathBuf;
use std::process::ExitCode;
use std::time::Duration;

use tokio_stream::StreamExt;
use wdt_spike_s5_linux::clipboard_observation::ClipboardObservation;
use wdt_spike_s5_linux::data_control_owner::{DataControlOwner, OfferedMimeType};
use wdt_spike_s5_linux::data_control_watcher::{
    DataControlWatcher, PASSWORD_MANAGER_HINT_MIME_TYPE, SelectionKind, TEXT_MIME_TYPE,
    URI_LIST_MIME_TYPE,
};
use wdt_spike_s5_linux::spike_error::SpikeError;
use wdt_spike_s5_linux::wayland_session::list_globals;

const SECRET_FLAG: &str = "--secret";
const SECRET_VALUE: &str = "secret";
const OWNER_WAKE_INTERVAL: Duration = Duration::from_secs(3600);

fn list(socket: PathBuf) -> Result<(), SpikeError> {
    for offered in list_globals(&socket)? {
        println!("{}", serde_json::to_string(&offered)?);
    }
    Ok(())
}

async fn watch(socket: PathBuf) -> Result<(), SpikeError> {
    let mut watcher = DataControlWatcher::start(socket)?;
    let mut changes = watcher.subscribe().ok_or(SpikeError::WorkerStopped)?;
    println!("ready");
    while let Some(change) = changes.next().await {
        let observation = ClipboardObservation::builder()
            .backend("wayland-wlr-data-control".to_owned())
            .selection(
                match change.selection_kind {
                    SelectionKind::Clipboard => "CLIPBOARD",
                    SelectionKind::Primary => "PRIMARY",
                }
                .to_owned(),
            )
            .is_marked_secret(change.is_marked_secret())
            .uri_list(change.uri_list)
            .maybe_text(change.text)
            .target_names(change.mime_types)
            .build();
        println!("{}", serde_json::to_string(&observation)?);
    }
    Ok(())
}

fn own(socket: PathBuf, arguments: &[String]) -> Result<(), SpikeError> {
    let is_secret = arguments.iter().any(|argument| argument == SECRET_FLAG);
    let mut plain = arguments.iter().filter(|argument| *argument != SECRET_FLAG);
    let text = plain.next().cloned().unwrap_or_default();
    let uris: Vec<&String> = plain.collect();
    let mut offered = vec![OfferedMimeType {
        mime_type: TEXT_MIME_TYPE.to_owned(),
        content: text.into_bytes(),
    }];
    if !uris.is_empty() {
        let content = uris
            .iter()
            .map(|uri| format!("{uri}\r\n"))
            .collect::<String>();
        offered.push(OfferedMimeType {
            mime_type: URI_LIST_MIME_TYPE.to_owned(),
            content: content.into_bytes(),
        });
    }
    if is_secret {
        offered.push(OfferedMimeType {
            mime_type: PASSWORD_MANAGER_HINT_MIME_TYPE.to_owned(),
            content: SECRET_VALUE.as_bytes().to_vec(),
        });
    }
    DataControlOwner::claim_clipboard(socket, offered)?;
    println!("owning");
    loop {
        std::thread::sleep(OWNER_WAKE_INTERVAL);
    }
}

#[tokio::main(flavor = "current_thread")]
async fn main() -> ExitCode {
    let arguments: Vec<String> = std::env::args().skip(1).collect();
    let outcome = match arguments.as_slice() {
        [command, socket] if command == "list" => list(PathBuf::from(socket)),
        [command, socket] if command == "watch" => watch(PathBuf::from(socket)).await,
        [command, socket, rest @ ..] if command == "own" => own(PathBuf::from(socket), rest),
        _ => {
            eprintln!(
                "usage: s5-wayland-clipboard list <socket path> | watch <socket path> | own <socket path> <text> [uri...] [--secret]"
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
