#![cfg(target_os = "linux")]

mod support;

use std::path::PathBuf;
use std::process::{Command, Stdio};

use serde_json::Value;
use support::*;

fn can_create_user_and_network_namespaces() -> bool {
    Command::new("unshare")
        .args(["--user", "--map-root-user", "--net", "true"])
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .status()
        .map(|status| status.success())
        .unwrap_or(false)
}

fn received_fingerprints(lines: &[Value]) -> Vec<String> {
    fingerprints_of(&records_with_kind(lines, "beacon"))
}

fn reply_fingerprints(lines: &[Value]) -> Vec<String> {
    let replies: Vec<&Value> = lines
        .iter()
        .filter(|line| line["event"] == "reply")
        .collect();
    fingerprints_of(&replies)
}

#[test]
fn two_network_namespaces_over_a_veth_pair_exchange_multicast_and_broadcast_beacons() {
    if !can_create_user_and_network_namespaces() {
        return skip_test("unshare --user --map-root-user --net is not permitted on this host");
    }
    let output_directory = PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("two_namespaces");
    let _ = std::fs::remove_dir_all(&output_directory);
    let script = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("scripts/two_namespaces.sh");

    let status = Command::new("bash")
        .arg(script)
        .arg(PEER_BINARY)
        .arg(&output_directory)
        .status()
        .expect("run namespace script");
    assert!(status.success());

    let read = |name: &str| read_json_lines(&output_directory.join(format!("{name}.jsonl")));
    let joined = read("joined");
    let second = read("second");
    let restricted = read("restricted");
    let permissive = read("permissive");

    for lines in [&joined, &second, &permissive] {
        assert!(received_fingerprints(lines).contains(&"aaaaaaaaaaaaaaaa".to_string()));
    }
    assert!(!received_fingerprints(&restricted).contains(&"aaaaaaaaaaaaaaaa".to_string()));

    assert!(!received_fingerprints(&joined).contains(&"1111111111111111".to_string()));
    assert!(
        summary_of(&joined)["ownBeaconsDroppedCount"]
            .as_u64()
            .unwrap()
            >= 2
    );
    assert!(received_fingerprints(&second).contains(&"1111111111111111".to_string()));

    let multicast_replies = reply_fingerprints(&read("multicast_query"));
    for expected in ["1111111111111111", "2222222222222222", "4444444444444444"] {
        assert!(
            multicast_replies.contains(&expected.to_string()),
            "{expected}"
        );
    }
    assert!(!multicast_replies.contains(&"3333333333333333".to_string()));

    for lines in [&joined, &second, &restricted, &permissive] {
        assert!(received_fingerprints(lines).contains(&"cccccccccccccccc".to_string()));
    }
    let broadcast_replies = reply_fingerprints(&read("broadcast_query"));
    for expected in [
        "1111111111111111",
        "2222222222222222",
        "3333333333333333",
        "4444444444444444",
    ] {
        assert!(
            broadcast_replies.contains(&expected.to_string()),
            "{expected}"
        );
    }
}
