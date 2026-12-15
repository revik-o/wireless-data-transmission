# Spike S2: discovery and local network access

Date: 2026-12-15. Work packages: WP-0.S2b (Android, `spikes/S2/android/`) and WP-0.S2a (Rust on Linux and Windows, `spikes/S2/desktop/`). The full tables, commands and captured output are in the two README files; this note gives the conclusions for Phase 1 and the split between CI and checkpoint H1.

Labels: M measured, D taken from documentation, H1 needs real Wi-Fi or real devices.

## Conclusions for Phase 1

1. **Android 17 local network permission (M, API 37 emulator).** An app that targets API 37 without `ACCESS_LOCAL_NETWORK` is blocked in three different ways:
   - UDP sends to the group, to the broadcast address or to a LAN address fail with `IOException: sendto failed: EPERM`;
   - TCP connects time out silently;
   - inbound datagrams are dropped silently.

   Bind and `joinGroup` succeed. Granting the permission restores everything. An app that targets 36 is not affected, and `checkSelfPermission` reports it as granted. Consequence: the discovery and transfer modules must check the permission up front and report it as its own failure. A timeout or an empty peer list must never be the only signal.
2. **Multicast membership scope (M, Linux namespaces).** By default, a Linux socket that has not joined the group still receives traffic for groups that other sockets on the host joined (`IP_MULTICAST_ALL` is on). Java's `MulticastSocket` behaves as if it were off. The Rust receiver must call `set_multicast_all_v4(false)`. The spike does this.
3. **Interfaces (M).** The interface list must be enumerated again when interfaces change. A new interface was missed while it briefly showed NO-CARRIER. A broadcast address derived from the netmask is dropped by a receiver whose interface has no broadcast address set.
4. **Same-host delivery (M, this workstation).** wlan0 did not deliver the host's own multicast and broadcast datagrams to a local socket; plain Python fails the same way. The suspected cause is `rp_filter=2`, unconfirmed. Tests must not depend on same-host loopback over a Wi-Fi interface. Use network namespaces instead: `unshare --user --map-root-user --net` and a veth pair work without root.
5. **Fingerprint validation.** Rust rejects fingerprints that are not 16 lowercase hex digits; Kotlin and the Python host peer do not validate. PROTOCOL.md must state one rule (WP-1.1).
6. **Test design lesson.** In both halves, the first review found tests that pass silently: a reader that swallowed errors, a listener whose exit status was ignored, and a probe that turned errors into `SKIPPED`. Phase 1 tests that assert "nothing arrived" must first prove that the receiver was alive.

## Works in CI

- Android emulators, API 19 and 37 (M):
  - discovery inside one device: multicast, broadcast, query with unicast reply, own-beacon drop;
  - MulticastLock calls;
  - the full API 37 permission matrix;
  - device to host by unicast through `10.0.2.2` and by subnet broadcast, with replies coming back;
  - multicast and unicast between two API 37 emulators sharing a virtual Wi-Fi.
- Emulator NAT limits (M):
  - multicast does not cross between emulator and host in either direction;
  - host to device needs `adb emu redir add udp:P:P`;
  - API 19 has no virtual Wi-Fi, so it cannot join the two-emulator setup.
- Linux (M):
  - the beacon codec and interface selection;
  - two hosts in network namespaces: multicast, query and reply, broadcast, own-beacon drop, membership scope;
  - the namespace test prints `SKIPPED` if the runner forbids unprivileged user namespaces.
- Windows (M): the code compiles with clippy for `x86_64-pc-windows-msvc`. Running it is H1.

## Needs checkpoint H1

- Multicast and broadcast through a real access point, including client isolation and IGMP snooping.
- Whether Android needs the MulticastLock to receive with the screen off. The emulator does not filter, so it proves nothing here.
- The `ACCESS_LOCAL_NETWORK` dialog, its denial and its later revocation on a real API 37 device.
- Discovery between a real API 19 device and a real API 37 device, and between Android and Windows.
- Choosing the interface when Wi-Fi and mobile data are both up (Android), and with several adapters, VPNs and virtual adapters (Windows, Linux).
- The Windows Defender Firewall prompt and the installer rule.
- Interface changes while running: Wi-Fi reconnect and hotspot start.
