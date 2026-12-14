use std::io::{BufRead, BufReader};
use std::process::{Child, Command, Stdio};
use std::thread;

use wdt_spike_s1::hexadecimal::encode_lowercase;
use wdt_spike_s1::peer_session::{bind_listener, run_initiator, run_responder};

const PEER_BINARY: &str = env!("CARGO_BIN_EXE_s1-peer");

struct PeerOutput {
    handshake_hash: String,
}

fn parse_peer_output(standard_output: &str) -> PeerOutput {
    let lines: Vec<&str> = standard_output.lines().collect();
    assert_eq!(lines.len(), 2, "standard output was {standard_output:?}");
    let hash_text = lines[0].strip_prefix("handshake-hash ").unwrap();
    assert_eq!(hash_text.len(), 64);
    assert!(
        hash_text
            .chars()
            .all(|character| matches!(character, '0'..='9' | 'a'..='f'))
    );
    assert_eq!(lines[1], "ok");
    assert!(standard_output.ends_with("ok\n"));
    PeerOutput {
        handshake_hash: hash_text.to_string(),
    }
}

fn spawn_responder_process() -> (Child, String) {
    let mut child = Command::new(PEER_BINARY)
        .args(["respond", "--listen", "127.0.0.1:0"])
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .unwrap();
    let mut standard_error = BufReader::new(child.stderr.take().unwrap());
    let mut announcement = String::new();
    standard_error.read_line(&mut announcement).unwrap();
    let address = announcement
        .trim()
        .strip_prefix("listening ")
        .unwrap()
        .to_string();
    (child, address)
}

#[test]
fn library_initiator_and_library_responder_agree_on_the_handshake_hash() {
    let (listener, address) = bind_listener("127.0.0.1:0").unwrap();
    let responder = thread::spawn(move || run_responder(&listener));

    let initiator_report = run_initiator(address).unwrap();
    let responder_report = responder.join().unwrap().unwrap();

    assert_eq!(initiator_report.handshake_hash.len(), 32);
    assert_eq!(
        initiator_report.handshake_hash,
        responder_report.handshake_hash
    );
}

#[test]
fn library_initiator_completes_the_script_against_the_responder_process() {
    let (child, address) = spawn_responder_process();

    let initiator_report = run_initiator(address).unwrap();
    let responder_output = child.wait_with_output().unwrap();

    assert!(responder_output.status.success());
    let parsed = parse_peer_output(&String::from_utf8(responder_output.stdout).unwrap());
    assert_eq!(
        parsed.handshake_hash,
        encode_lowercase(&initiator_report.handshake_hash)
    );
}

#[test]
fn initiator_process_completes_the_script_against_the_library_responder() {
    let (listener, address) = bind_listener("127.0.0.1:0").unwrap();
    let responder = thread::spawn(move || run_responder(&listener));

    let initiator_output = Command::new(PEER_BINARY)
        .args(["initiate", "--connect", &address.to_string()])
        .output()
        .unwrap();
    let responder_report = responder.join().unwrap().unwrap();

    assert!(initiator_output.status.success());
    let parsed = parse_peer_output(&String::from_utf8(initiator_output.stdout).unwrap());
    assert_eq!(
        parsed.handshake_hash,
        encode_lowercase(&responder_report.handshake_hash)
    );
}

#[test]
fn initiator_process_and_responder_process_print_matching_handshake_hashes() {
    let (responder_child, address) = spawn_responder_process();

    let initiator_output = Command::new(PEER_BINARY)
        .args(["initiate", "--connect", &address])
        .output()
        .unwrap();
    let responder_output = responder_child.wait_with_output().unwrap();

    assert!(initiator_output.status.success());
    assert!(responder_output.status.success());
    let initiator_parsed = parse_peer_output(&String::from_utf8(initiator_output.stdout).unwrap());
    let responder_parsed = parse_peer_output(&String::from_utf8(responder_output.stdout).unwrap());
    assert_eq!(
        initiator_parsed.handshake_hash,
        responder_parsed.handshake_hash
    );
}

#[test]
fn initiator_process_exits_non_zero_when_nothing_listens() {
    let (listener, address) = bind_listener("127.0.0.1:0").unwrap();
    drop(listener);

    let initiator_output = Command::new(PEER_BINARY)
        .args(["initiate", "--connect", &address.to_string()])
        .output()
        .unwrap();

    assert!(!initiator_output.status.success());
    assert!(initiator_output.stdout.is_empty());
}
