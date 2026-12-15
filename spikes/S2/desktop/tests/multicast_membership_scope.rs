#![cfg(target_os = "linux")]

mod support;

use support::*;

const JOINED_FINGERPRINT: &str = "1111111111111111";
const UNJOINED_RESTRICTED_FINGERPRINT: &str = "2222222222222222";
const UNJOINED_PERMISSIVE_FINGERPRINT: &str = "3333333333333333";
const ANNOUNCER_FINGERPRINT: &str = "aaaaaaaaaaaaaaaa";

#[test]
fn socket_that_did_not_join_gets_group_traffic_only_when_multicast_all_is_left_on() {
    if multicast_ready_interface().is_none() {
        return;
    }
    let port = 47111;
    let joined = RunningListener::start(port, JOINED_FINGERPRINT, &[]);
    let restricted = RunningListener::start(
        port,
        UNJOINED_RESTRICTED_FINGERPRINT,
        &["--skip-group-join"],
    );
    let permissive = RunningListener::start(
        port,
        UNJOINED_PERMISSIVE_FINGERPRINT,
        &["--skip-group-join", "--receive-unjoined-groups"],
    );

    run_announce(port, ANNOUNCER_FINGERPRINT, &[]);

    assert!(!records_with_kind(&joined.finish(), "beacon").is_empty());
    assert!(records_with_kind(&restricted.finish(), "beacon").is_empty());
    assert!(!records_with_kind(&permissive.finish(), "beacon").is_empty());
}
