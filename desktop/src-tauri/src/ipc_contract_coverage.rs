use std::collections::BTreeSet;
use std::path::{Path, PathBuf};

use serde_json::json;
use wdt_ipc_contract::{IpcCommandNames, IpcEventNames, ProvisionalIpcNames};

use crate::ipc_command_probe::{application_with_window, invoke};

fn source_directory() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("src")
}

fn source_texts_except_this_file() -> Vec<(PathBuf, String)> {
    let mut texts = Vec::new();
    let mut pending_directories = vec![source_directory()];
    while let Some(directory) = pending_directories.pop() {
        for entry in std::fs::read_dir(directory).unwrap() {
            let path = entry.unwrap().path();
            let is_this_file = path.file_name().is_some_and(|name| name == "ipc_contract_coverage.rs");
            if path.is_dir() {
                pending_directories.push(path);
            } else if path.extension().is_some_and(|extension| extension == "rs") && !is_this_file {
                texts.push((path.clone(), std::fs::read_to_string(&path).unwrap()));
            }
        }
    }
    texts
}

fn handler_function_names(application_state_source: &str) -> BTreeSet<String> {
    let after_opening = application_state_source
        .split_once("generate_handler![")
        .map(|(_, rest)| rest)
        .unwrap_or_default();
    let listed = after_opening
        .split_once(']')
        .map(|(listed, _)| listed)
        .unwrap_or_default();
    listed
        .split(',')
        .map(str::trim)
        .filter(|entry| !entry.is_empty())
        .map(|entry| entry.rsplit("::").next().unwrap_or(entry).to_owned())
        .collect()
}

fn emitted_event_names(source_text: &str, path: &Path) -> Vec<String> {
    source_text
        .split(".emit")
        .skip(1)
        .filter_map(|call| {
            let (event_argument_index, arguments) = match call.strip_prefix("_to(") {
                Some(arguments) => (1, arguments),
                None => (0, call.strip_prefix("_filter(").or_else(|| call.strip_prefix('('))?),
            };
            let argument = arguments
                .split(',')
                .nth(event_argument_index)
                .unwrap_or_default()
                .trim();
            let constant = argument.strip_prefix("IpcEventNames::").unwrap_or_else(|| {
                panic!(
                    "{} emits an event that is not named by an IpcEventNames constant",
                    path.display()
                )
            });
            Some(constant.to_lowercase().replace('_', "-"))
        })
        .collect()
}

fn is_unknown_command(outcome: &Result<serde_json::Value, serde_json::Value>) -> bool {
    outcome
        .as_ref()
        .err()
        .and_then(serde_json::Value::as_str)
        .is_some_and(|message| message.contains("not found"))
}

#[test]
fn every_command_with_a_handler_is_registered_with_tauri() {
    let (_state, _application, window) = application_with_window();

    for command in IpcCommandNames::WITH_HANDLER {
        let outcome = invoke(&window, command, json!({}));

        assert!(!is_unknown_command(&outcome), "{command} has no registered handler");
    }
}

#[test]
fn every_provisional_command_without_a_handler_is_not_registered_yet() {
    let (_state, _application, window) = application_with_window();

    for provisional in ProvisionalIpcNames::COMMANDS_WITHOUT_HANDLER {
        let outcome = invoke(&window, provisional.name(), json!({}));

        assert!(
            is_unknown_command(&outcome),
            "{} has a handler; remove its provisional mark",
            provisional.name()
        );
    }
}

#[test]
fn the_registered_commands_are_exactly_the_contract_commands_with_a_handler() {
    let source = std::fs::read_to_string(source_directory().join("application_state.rs")).unwrap();

    let registered = handler_function_names(&source);

    let in_contract: BTreeSet<String> = IpcCommandNames::WITH_HANDLER
        .iter()
        .map(|command| (*command).to_owned())
        .collect();
    assert_eq!(registered, in_contract);
}

#[test]
fn the_emitted_events_are_exactly_the_contract_events_with_an_emitter() {
    let mut emitted = BTreeSet::new();
    for (path, text) in source_texts_except_this_file() {
        emitted.extend(emitted_event_names(&text, &path));
    }

    let in_contract: BTreeSet<String> = IpcEventNames::WITH_EMITTER
        .iter()
        .map(|event| (*event).to_owned())
        .collect();
    assert_eq!(emitted, in_contract);
}

#[test]
fn every_name_with_a_backend_is_either_complete_or_marked_provisional() {
    let every_command = IpcCommandNames::all();
    let every_event = IpcEventNames::all();

    for provisional in ProvisionalIpcNames::COMMANDS_WITHOUT_HANDLER
        .iter()
        .chain(ProvisionalIpcNames::COMMANDS_WITHOUT_FRONTEND_CALLER)
    {
        assert!(
            every_command.contains(&provisional.name()),
            "{} is unknown",
            provisional.name()
        );
    }
    for provisional in ProvisionalIpcNames::EVENTS_WITHOUT_EMITTER {
        assert!(
            every_event.contains(&provisional.name()),
            "{} is unknown",
            provisional.name()
        );
    }
}
