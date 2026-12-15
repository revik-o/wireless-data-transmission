mod support;

use std::net::{Ipv4Addr, SocketAddrV4, UdpSocket};
use std::time::Duration;

use support::*;

const FIRST_FINGERPRINT: &str = "1111111111111111";
const SECOND_FINGERPRINT: &str = "2222222222222222";
const ANNOUNCER_FINGERPRINT: &str = "aaaaaaaaaaaaaaaa";

#[test]
fn two_listeners_share_the_port_and_both_receive_multicast_beacon() {
    let Some(interface) = multicast_ready_interface() else {
        return;
    };
    let port = 47101;
    let first = RunningListener::start(port, FIRST_FINGERPRINT, &[]);
    let second = RunningListener::start(port, SECOND_FINGERPRINT, &[]);
    assert!(
        first.ready["joinedInterfaces"]
            .as_array()
            .unwrap()
            .iter()
            .any(|name| *name == interface.name.as_str())
    );

    run_announce(port, ANNOUNCER_FINGERPRINT, &[]);

    for lines in [first.finish(), second.finish()] {
        let beacons = records_with_kind(&lines, "beacon");
        assert_eq!(fingerprints_of(&beacons)[0], ANNOUNCER_FINGERPRINT);
        assert_eq!(beacons[0]["interface"], interface.name.as_str());
    }
}

#[test]
fn listener_drops_beacon_that_carries_its_own_fingerprint() {
    if multicast_ready_interface().is_none() {
        return;
    }
    let port = 47102;
    let first = RunningListener::start(port, FIRST_FINGERPRINT, &[]);
    let second = RunningListener::start(port, SECOND_FINGERPRINT, &[]);

    run_announce(port, FIRST_FINGERPRINT, &[]);

    let first_lines = first.finish();
    let second_lines = second.finish();
    assert!(records_with_kind(&first_lines, "beacon").is_empty());
    assert!(
        summary_of(&first_lines)["ownBeaconsDroppedCount"]
            .as_u64()
            .unwrap()
            >= 1
    );
    let second_beacons = records_with_kind(&second_lines, "beacon");
    assert_eq!(fingerprints_of(&second_beacons)[0], FIRST_FINGERPRINT);
}

#[test]
fn every_listener_answers_a_multicast_query_with_a_unicast_beacon() {
    if multicast_ready_interface().is_none() {
        return;
    }
    let port = 47103;
    let first = RunningListener::start(port, FIRST_FINGERPRINT, &[]);
    let second = RunningListener::start(port, SECOND_FINGERPRINT, &[]);

    let announced = run_announce(port, ANNOUNCER_FINGERPRINT, &["--query"]);

    let replies: Vec<_> = announced
        .iter()
        .filter(|line| line["event"] == "reply")
        .collect();
    let reply_fingerprints = fingerprints_of(&replies);
    assert!(reply_fingerprints.contains(&FIRST_FINGERPRINT.to_string()));
    assert!(reply_fingerprints.contains(&SECOND_FINGERPRINT.to_string()));
    for lines in [first.finish(), second.finish()] {
        let queries = records_with_kind(&lines, "query");
        assert!(!queries.is_empty());
        assert!(queries.iter().all(|query| query["answered"] == true));
        assert!(summary_of(&lines)["answeredQueryCount"].as_u64().unwrap() >= 1);
    }
}

#[test]
fn subnet_broadcast_beacon_and_query_reach_listener_that_never_joined_the_group() {
    let Some(interface) = broadcast_ready_interface() else {
        return;
    };
    let port = 47104;
    let listener = RunningListener::start(port, FIRST_FINGERPRINT, &["--skip-group-join"]);
    assert!(
        listener.ready["joinedInterfaces"]
            .as_array()
            .unwrap()
            .is_empty()
    );

    run_announce(port, ANNOUNCER_FINGERPRINT, &["--broadcast"]);
    let announced = run_announce(port, ANNOUNCER_FINGERPRINT, &["--broadcast", "--query"]);

    let reply_fingerprints = fingerprints_of(
        &announced
            .iter()
            .filter(|line| line["event"] == "reply")
            .collect::<Vec<_>>(),
    );
    assert!(reply_fingerprints.contains(&FIRST_FINGERPRINT.to_string()));
    let lines = listener.finish();
    let beacons = records_with_kind(&lines, "beacon");
    assert_eq!(fingerprints_of(&beacons)[0], ANNOUNCER_FINGERPRINT);
    assert_eq!(beacons[0]["interface"], interface.name.as_str());
    assert!(!records_with_kind(&lines, "query").is_empty());
}

#[test]
fn listener_answers_unicast_query_from_a_loopback_source_like_the_emulator_gateway() {
    let port = 47105;
    let listener = RunningListener::start(port, FIRST_FINGERPRINT, &["--skip-group-join"]);
    let socket = UdpSocket::bind((Ipv4Addr::LOCALHOST, 0)).unwrap();
    socket
        .set_read_timeout(Some(Duration::from_secs(2)))
        .unwrap();
    let destination = SocketAddrV4::new(Ipv4Addr::LOCALHOST, port);

    socket.send_to(b"WDT-S2 ?", destination).unwrap();

    let mut buffer = [0u8; 1024];
    let (length, source) = socket.recv_from(&mut buffer).unwrap();
    assert_eq!(source.port(), port);
    assert_eq!(
        std::str::from_utf8(&buffer[..length]).unwrap(),
        r#"WDT-S2 {"deviceName":"listener-1111111111111111","fingerprint":"1111111111111111","port":47002}"#
    );
    let lines = listener.finish();
    assert_eq!(
        records_with_kind(&lines, "query")[0]["source"]
            .as_str()
            .unwrap()
            .split(':')
            .next()
            .unwrap(),
        "127.0.0.1"
    );
}

#[test]
fn listener_counts_and_skips_datagrams_that_are_not_discovery_messages() {
    let port = 47106;
    let listener = RunningListener::start(port, FIRST_FINGERPRINT, &["--skip-group-join"]);
    let socket = UdpSocket::bind((Ipv4Addr::LOCALHOST, 0)).unwrap();

    socket
        .send_to(b"garbage", SocketAddrV4::new(Ipv4Addr::LOCALHOST, port))
        .unwrap();

    let lines = listener.finish();
    assert_eq!(summary_of(&lines)["malformedDatagramCount"], 1);
    assert_eq!(summary_of(&lines)["receivedCount"], 0);
}
