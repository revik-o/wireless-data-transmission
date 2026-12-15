#![allow(dead_code)]

use std::io::{BufRead, BufReader, ErrorKind, Read};
use std::net::{Ipv4Addr, SocketAddrV4, UdpSocket};
use std::path::Path;
use std::process::{Child, ChildStdout, Command, Stdio};
use std::time::Duration;

use serde_json::Value;
use socket2::{Domain, Protocol, Socket, Type};
use wdt_spike_s2::discovery_constants::GROUP_ADDRESS;
use wdt_spike_s2::discovery_interface::DiscoveryInterface;
use wdt_spike_s2::interface_catalog::discover_interfaces;

pub const PEER_BINARY: &str = env!("CARGO_BIN_EXE_s2-peer");

pub fn skip_test(reason: &str) {
    println!("SKIPPED: {reason}");
}

const MULTICAST_PROBE_PORT: u16 = 47190;
const BROADCAST_PROBE_PORT: u16 = 47191;
const PROBE_ATTEMPTS: usize = 5;
const PROBE_RECEIVE_TIMEOUT: Duration = Duration::from_millis(300);

fn host_delivers_own_datagrams(interface: &DiscoveryInterface, is_broadcast: bool) -> bool {
    let port = if is_broadcast {
        BROADCAST_PROBE_PORT
    } else {
        MULTICAST_PROBE_PORT
    };
    let destination = if is_broadcast {
        SocketAddrV4::new(
            interface.broadcast_address.expect("broadcast address"),
            port,
        )
    } else {
        SocketAddrV4::new(GROUP_ADDRESS, port)
    };
    let receiver = Socket::new(Domain::IPV4, Type::DGRAM, Some(Protocol::UDP)).expect("receiver");
    receiver.set_reuse_address(true).expect("receiver reuse");
    receiver
        .bind(&SocketAddrV4::new(Ipv4Addr::UNSPECIFIED, port).into())
        .expect("receiver bind");
    receiver
        .join_multicast_v4(&GROUP_ADDRESS, &interface.address)
        .expect("receiver join");
    receiver
        .set_read_timeout(Some(PROBE_RECEIVE_TIMEOUT))
        .expect("receiver timeout");
    let sender = Socket::new(Domain::IPV4, Type::DGRAM, Some(Protocol::UDP)).expect("sender");
    sender
        .set_multicast_if_v4(&interface.address)
        .expect("sender interface");
    sender.set_multicast_loop_v4(true).expect("sender loop");
    sender.set_multicast_ttl_v4(1).expect("sender ttl");
    sender.set_broadcast(true).expect("sender broadcast");
    sender
        .bind(&SocketAddrV4::new(interface.address, 0).into())
        .expect("sender bind");
    let receiver: UdpSocket = receiver.into();
    let sender: UdpSocket = sender.into();
    let mut buffer = [0u8; 16];
    for _ in 0..PROBE_ATTEMPTS {
        sender.send_to(b"probe", destination).expect("probe send");
        match receiver.recv_from(&mut buffer) {
            Ok(_) => return true,
            Err(failure)
                if matches!(failure.kind(), ErrorKind::WouldBlock | ErrorKind::TimedOut) => {}
            Err(failure) => panic!("probe receive failed: {failure}"),
        }
    }
    false
}

fn ready_interface(is_broadcast: bool) -> Option<DiscoveryInterface> {
    let route = if is_broadcast {
        "broadcast"
    } else {
        "multicast"
    };
    let interfaces = discover_interfaces().expect("interface enumeration");
    let Some(interface) = interfaces
        .into_iter()
        .find(|interface| !is_broadcast || interface.broadcast_address.is_some())
    else {
        skip_test(&format!(
            "no up, non-loopback IPv4 interface usable for {route}"
        ));
        return None;
    };
    if host_delivers_own_datagrams(&interface, is_broadcast) {
        Some(interface)
    } else {
        skip_test(&format!(
            "host does not loop back its own {route} datagrams on {} ({}); the namespace test covers this path",
            interface.name, interface.address
        ));
        None
    }
}

pub fn multicast_ready_interface() -> Option<DiscoveryInterface> {
    ready_interface(false)
}

pub fn broadcast_ready_interface() -> Option<DiscoveryInterface> {
    ready_interface(true)
}

pub fn read_json_lines(path: &Path) -> Vec<Value> {
    std::fs::read_to_string(path)
        .unwrap_or_default()
        .lines()
        .map(|line| serde_json::from_str(line).expect("json line"))
        .collect()
}

#[derive(bon::Builder)]
pub struct RunningListener {
    child: Child,
    reader: BufReader<ChildStdout>,
    pub ready: Value,
}

impl RunningListener {
    pub fn start(port: u16, fingerprint: &str, extra_arguments: &[&str]) -> RunningListener {
        let mut child = Command::new(PEER_BINARY)
            .args(["listen", "--seconds", "5"])
            .args(["--discovery-port", &port.to_string()])
            .args(["--fingerprint", fingerprint])
            .args(["--device-name", &format!("listener-{fingerprint}")])
            .args(extra_arguments)
            .stdout(Stdio::piped())
            .spawn()
            .expect("spawn listener");
        let stdout = child.stdout.take().expect("listener stdout");
        let mut reader = BufReader::new(stdout);
        let mut first_line = String::new();
        reader.read_line(&mut first_line).expect("ready line");
        let ready: Value = serde_json::from_str(&first_line).expect("ready json");
        assert_eq!(ready["event"], "ready");
        RunningListener::builder()
            .child(child)
            .reader(reader)
            .ready(ready)
            .build()
    }

    pub fn finish(mut self) -> Vec<Value> {
        let lines: Vec<Value> = self
            .reader
            .by_ref()
            .lines()
            .map(|line| serde_json::from_str(&line.expect("line")).expect("json line"))
            .collect();
        let status = self.child.wait().expect("listener exit");
        assert!(status.success(), "listener exited with {status}");
        assert!(
            lines.iter().any(|line| line["event"] == "summary"),
            "listener printed no summary line"
        );
        lines
    }
}

impl Drop for RunningListener {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

pub fn run_announce(port: u16, fingerprint: &str, extra_arguments: &[&str]) -> Vec<Value> {
    let output = Command::new(PEER_BINARY)
        .args(["announce", "--count", "2"])
        .args(["--discovery-port", &port.to_string()])
        .args(["--fingerprint", fingerprint])
        .args(["--device-name", &format!("announcer-{fingerprint}")])
        .args(extra_arguments)
        .output()
        .expect("run announce");
    assert!(
        output.status.success(),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
    String::from_utf8(output.stdout)
        .expect("utf8")
        .lines()
        .map(|line| serde_json::from_str(line).expect("json line"))
        .collect()
}

pub fn records_with_kind<'a>(lines: &'a [Value], kind: &str) -> Vec<&'a Value> {
    lines.iter().filter(|line| line["kind"] == kind).collect()
}

pub fn fingerprints_of(records: &[&Value]) -> Vec<String> {
    records
        .iter()
        .filter_map(|record| record["fingerprint"].as_str().map(str::to_string))
        .collect()
}

pub fn summary_of(lines: &[Value]) -> &Value {
    lines
        .iter()
        .find(|line| line["event"] == "summary")
        .expect("summary line")
}
