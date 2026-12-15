# Spike S2, desktop half: Rust discovery beacons on Linux and Windows

Own Cargo project, not a member of the `desktop/` workspace. Edition 2024, `socket2` 0.6.7 (feature `all`), `if-addrs` 0.16.0 for interface enumeration, blocking sockets with read timeouts and no async runtime (the spike only needs a poll loop). The beacon contract is the one in `docs/plan/work-packages/WP-0.S2a.md`: `WDT-S2 ` followed by `{"deviceName","fingerprint","port"}`, query `WDT-S2 ?`, group `239.255.47.1:47001`, TTL 1, subnet broadcast fallback, unicast replies, own beacons dropped by fingerprint.

## What it contains

| Part | Purpose |
|---|---|
| `src/discovery_message.rs`, `beacon.rs` | Encode and decode the beacon and the query; the fingerprint must be 16 lowercase hex digits |
| `src/interface_catalog.rs`, `discovery_interface.rs` | Up, non-loopback, non-link-local IPv4 interfaces; skips `docker*`, `veth*`, `br-*`, `vboxnet*`, `vmnet*`, `tun*`, `tap*`, `wg*`; derives the subnet broadcast address from the netmask when the OS reports none |
| `src/discovery_sockets.rs` | Receive socket: `SO_REUSEADDR`, plus `SO_REUSEPORT` and `IP_MULTICAST_ALL=0` on Linux, TTL 1, loop on, bound to `0.0.0.0:<port>`, `join_multicast_v4(group, interface)` per interface. Send socket per interface: `set_multicast_if_v4`, TTL 1, loop on, broadcast on, bound to the interface address |
| `src/beacon_listener.rs` | Receive loop with a 200 ms poll: drops own fingerprint, answers a query by unicast to its source, counts malformed datagrams, ignores `ConnectionReset` (`receive_failure.rs`) |
| `src/beacon_announcer.rs` | Sends a beacon or a query per interface to the group or to the subnet broadcast address, then collects unicast replies for 1.5 s |
| `src/main.rs` | `s2-peer`, output is always JSON lines |
| `tests/two_peers_on_one_host.rs` | Two listeners on one port on this host (multicast, broadcast, query and reply, own drop) plus loopback-source tests |
| `tests/network_namespaces.rs`, `scripts/two_namespaces.sh` | Two network namespaces over a veth pair, no root: four listeners on port 47001 in one namespace, announcer in the other |
| `tests/multicast_membership_scope.rs` | `IP_MULTICAST_ALL` measurement on the host |

## Commands

All in `spikes/S2/desktop/`.

    cargo test
    cargo clippy --all-targets -- -D warnings
    cargo clippy --all-targets --target x86_64-pc-windows-msvc -- -D warnings
    cargo fmt --check
    cargo run --bin s2-peer -- listen --seconds 30 [--discovery-port 47001] [--device-name N] [--fingerprint F] [--tcp-port P] [--skip-group-join] [--receive-unjoined-groups]
    cargo run --bin s2-peer -- announce --count 3 [--broadcast] [--query] [--discovery-port 47001] [--device-name N] [--fingerprint F]

`listen` prints `{"event":"ready"}`, then one line per received beacon or query (`source`, `kind`, `fingerprint`, `interface` when the source address is in an enumerated subnet, `answered`), then `{"event":"summary"}` with `receivedCount`, `answeredQueryCount`, `ownBeaconsDroppedCount`, `malformedDatagramCount`, `connectionResetIgnoredCount`. `announce` prints one `{"event":"reply"}` line per unicast reply to a query, then `{"event":"announced"}`. Tests that need a working path print `SKIPPED: <reason>` and return; run with `-- --nocapture` to see the reasons.

Namespace test by hand (no root; needs unprivileged user namespaces): `bash scripts/two_namespaces.sh $PWD/target/debug/s2-peer <output directory>`. It creates the namespaces with `unshare --user --map-root-user --net`, so nothing exists afterwards; its listeners and the namespace holder are stopped by their process ids.

## Results

M means measured on this host in this spike. D means taken from documentation and not run. H1 means it needs real Wi-Fi or Windows.

### Beacon codec, M

29 unit tests: exact bytes of the beacon (`WDT-S2 {"deviceName":...,"fingerprint":...,"port":...}`), a beacon in the Kotlin codec's key order with an escaped quote, non-ASCII device names, query, and rejection of a missing prefix, bad JSON, a missing field, a short or uppercase fingerprint and a port above 65535.

### Two namespaces over a veth pair, M (this works without root: `unshare --user --map-root-user --net`, then `ip link add ... type veth peer name ... netns <pid>`, `nsenter --net=/proc/<pid>/ns/net`)

| Case | Result |
|---|---|
| Multicast beacon to four sockets sharing `0.0.0.0:47001` (`SO_REUSEADDR` + `SO_REUSEPORT`) that joined the group | all joined sockets receive it, source `10.77.0.1`, interface `spk1` |
| Own beacon dropped by fingerprint | the listener with the announcer's fingerprint drops it (`ownBeaconsDroppedCount` 2), the other listener receives it |
| Multicast query | every listener that received it answers by unicast from port 47001 to the query's source port; the announcer's ephemeral socket gets the replies |
| Subnet broadcast beacon and query | received by joined and never-joined sockets, replies come back |
| Interface without a broadcast address | `if-addrs` reports none for an address added without `brd`; the catalog derives it from the netmask, but the receiving kernel then drops the datagram unless the receiving interface also has `brd` set (the script uses `brd +`, as every real interface has) |
| `IP_MULTICAST_ALL` | a socket that did not join the group and has `IP_MULTICAST_ALL=0` receives no group traffic; the same socket with the Linux default (on) receives the group traffic joined by other sockets of the host. Android's Java socket behaves like the first case (S2b). The receiver therefore turns it off by default (`set_multicast_all_v4(false)`); `--receive-unjoined-groups` restores the default for measuring. It still receives subnet broadcast |

### Two peers on this workstation (`wlan0`, 192.168.0.183), M

| Case | Result |
|---|---|
| Multicast and broadcast datagram sent from a socket bound to the `wlan0` address, received by a socket on the same host | not delivered, with the Rust code and with a 10-line Python script. Over `virbr0` and `lo` the same Python script delivers; unicast to the own `wlan0` address delivers. The cause was not confirmed (suspect: `rp_filter` is 2 on `wlan0`, which drops looped-back datagrams whose source is a local address; changing it needs root). A real second host is not affected, which the namespace test shows |
| Effect on tests | `two_peers_on_one_host.rs` probes the path first and prints `SKIPPED: host does not loop back its own multicast datagrams on wlan0 ...` for four of its six tests; the namespace test covers the same cases. The two loopback-source tests and `multicast_membership_scope.rs` (skipped here for the same reason) run elsewhere |
| Unicast query from `127.0.0.1` | answered; the reply comes from port 47001 |

### Android emulator to this host, M on API 37 (`Medium_Phone_API_37.0`, `-port 5554`)

The S2b app was not run; the emulator's `toybox nc -u` sent the same bytes, which is what `spikes/S2/android/README.md` (b) describes for the app.

| Case | Result |
|---|---|
| Emulator beacon unicast to `10.0.2.2:47001` | `s2-peer listen` printed it: source `127.0.0.1`, `interface` null, fingerprint and port intact |
| Emulator query unicast to `10.0.2.2:47001` | answered (`answered` true); the emulator's `nc` printed `WDT-S2 {"deviceName":"host-rust","fingerprint":"1111111111111111","port":47002}` |
| Multicast and broadcast from the emulator | not rerun; S2b measured that multicast does not cross the NAT and broadcast does |

### Fingerprint validation, a difference to settle in Phase 1

The Rust codec rejects an uppercase hex fingerprint and a fingerprint that is not 16 digits, in both directions. The Android codec does not validate the fingerprint. A Phase 1 beacon spec has to decide which side is right and put it into the vectors.

### Compile for Windows, M

`cargo clippy --all-targets --target x86_64-pc-windows-msvc -- -D warnings` is clean. `SO_REUSEPORT` and `IP_MULTICAST_ALL` are compiled out there (`#[cfg(target_os = "linux")]`).

### Documented, not run, D

- Windows reports ICMP port unreachable on a UDP socket as `ConnectionReset` from `recv_from`; the listener and the reply collection of `announce` count it (`connectionResetIgnoredCount`) and continue (`receive_failure.rs` is unit tested for that error kind only).
- On Linux, unicast to a port shared through `SO_REUSEPORT` goes to one of the sockets, chosen by a hash of the source. Discovery does not depend on it: replies go to the query sender's ephemeral port, and multicast and broadcast are delivered to every socket. On Windows, `SO_REUSEADDR` on UDP lets sockets share the port; which socket gets unicast is unspecified.

## Works in CI / Needs H1

Works in CI (Linux runner, no hardware):
- Beacon codec and unit tests, interface selection, the loopback-source tests.
- The namespace test, if the runner allows unprivileged user namespaces (it prints `SKIPPED` otherwise; GitHub's Ubuntu images may restrict them, which CI will show).
- The two-peers-on-one-host tests, if the runner's interface loops back its own datagrams (otherwise they print `SKIPPED`).
- Clippy for `x86_64-pc-windows-msvc`; on a Windows runner `cargo test` runs the codec, interface and loopback tests and the host tests with the same probe.

Needs H1 (real Wi-Fi, Windows):
- Windows Defender Firewall: the prompt for the first inbound UDP socket on 47001 on a private network, and whether the installer rule (CROSS_LANGUAGE_NETWORKING.md section 4) is enough on a public profile.
- Per-interface sending on Windows with several adapters (`set_multicast_if_v4` plus a bound send socket), including which adapter the OS picks when the interface is not set.
- VPN and virtual adapters on Windows (Hyper-V and WSL `vEthernet`, VirtualBox Host-Only, Tailscale, OpenVPN): the name filter in `interface_catalog.rs` lists only the Linux names, and Windows adapter names differ.
- Multicast and broadcast through a real access point with client isolation or IGMP snooping, against a real Android device and against Windows (this host could not receive its own datagrams, so no hardware path to another machine was exercised).
- Interface changes while running (Wi-Fi reconnect, hotspot start): the spike enumerates once at start. A freshly created veth showed `NO-CARRIER` for a moment and was missed by `is_oper_up`; Phase 1 must re-enumerate on change (`if-addrs` has `IfChangeNotifier`, not tried).
