# Spike S2, Android half: discovery sockets on API 19 and API 37

Own Gradle project, not part of `android/`. Same Gradle 9.8.1 wrapper, Kotlin 2.5.0, AGP 9.5.3 and AndroidX test pins as `spikes/S4/android/`. minSdk 19, compileSdk 37 (37.1). Set `sdk.dir` in `local.properties` (ignored by git). The beacon contract is the one in `docs/plan/work-packages/WP-0.S2b.md`: `WDT-S2 ` followed by `{"deviceName","fingerprint","port"}`, query `WDT-S2 ?`, group `239.255.47.1:47001`, TTL 1, subnet broadcast fallback, unicast replies, own beacons dropped by fingerprint.

## What it contains

| Part | Purpose |
|---|---|
| `app/src/main` | `BeaconReceiver` (`MulticastSocket`, `SO_REUSEADDR`, `joinGroup` on the located interface, drops own fingerprint, answers queries by unicast), `BeaconSender` (TTL 1, `setNetworkInterface`, group, subnet broadcast and unicast sends, waits for unicast replies), `WifiInterfaceLocator` (prefers `wlan*`), `WifiNetworkBinder` (`Network.bindSocket` from API 22), `MulticastLockHolder`, `DiscoveryMessageCodec` |
| flavors `permitted37`, `bare37`, `implicit36` | targetSdk 37 with `ACCESS_LOCAL_NETWORK` declared, targetSdk 37 without it, targetSdk 36 without it |
| `app/src/androidTest` | `loopback` (a), `host` (b), `localnetwork` (c), `crossemulator` (d). Measurements are written with `Instrumentation.sendStatus`, so they show up as `INSTRUMENTATION_STATUS` lines in `results/` |
| `scripts/host_peer.py` | Python 3 standard library host peer: listens on UDP 47001 with a group membership, logs every datagram as JSON lines, answers queries by unicast to the source, and pushes its beacon to the group and to `127.0.0.1:<redirected port>` every 500 ms |
| `scripts/summarize_host_log.py` | Counts what the host peer received, per kind, device name and source address |
| `scripts/run-phases.sh` | Builds the three flavors, then runs the phases on the emulator named by `ANDROID_SERIAL`. Starts a fresh host peer per phase and stops it by its process id. Sets `adb emu redir add udp:47102:47102` and removes it in the exit trap (no `adb forward` or `adb reverse` is used: both are TCP only) |
| `scripts/run-two-emulators.sh` | Test (d): receiver instrumentation on one emulator, sender on the other |
| `results/` | Captured output per API level and phase; `<phase>-host-peer.txt` is what the host peer saw during that phase |

## Commands

All in `spikes/S2/android/`. Boot one AVD at a time for `run-phases.sh` (the host peer owns UDP 47001 on the workstation).

    $ANDROID_HOME/emulator/emulator -avd WDT_API_19 -no-window -no-audio -no-boot-anim -no-snapshot -gpu swiftshader_indirect -port 5556
    ANDROID_SERIAL=emulator-5556 ./scripts/run-phases.sh
    $ANDROID_HOME/emulator/emulator -avd Medium_Phone_API_37.0 -no-window -no-audio -no-boot-anim -no-snapshot -gpu swiftshader_indirect -port 5554
    ANDROID_SERIAL=emulator-5554 ./scripts/run-phases.sh

Phases on API 37: `implicit36` (`localnetwork`, `loopback`, `host`), `bare37` (`localnetwork`), `permitted37` not granted (`localnetwork`), then `pm grant ... ACCESS_LOCAL_NETWORK` and `permitted37` granted (`localnetwork`, `loopback`, `host`). API 19: `implicit36` only, because the flavor does not matter below API 37. Test counts: `localnetwork` 9, `loopback` 12, `host` 6.

Test (d), two API 37 emulators on one virtual Wi-Fi (both from the same AVD, hence `-read-only`):

    emulator -avd Medium_Phone_API_37.0 -read-only -no-window -no-audio -no-boot-anim -no-snapshot -gpu swiftshader_indirect -port 5554 -wifi-server-port 9322
    emulator -avd Medium_Phone_API_37.0 -read-only -no-window -no-audio -no-boot-anim -no-snapshot -gpu swiftshader_indirect -port 5556 -wifi-client-port 9322
    SENDER_SERIAL=emulator-5554 RECEIVER_SERIAL=emulator-5556 RECEIVER_ADDRESS=10.0.2.17 ./scripts/run-two-emulators.sh

## Results

M means measured on an emulator in this spike (logs in `results/`). D means taken from documentation and not run. H1 means it needs real Wi-Fi.

### (a) Loopback on one device, M on API 19 and API 37

| Case | API 19 | API 37 |
|---|---|---|
| Multicast beacon from one socket reaches another peer's receiver (joined on the located interface) | works, source `10.0.2.15` (eth0) | works, source `10.0.2.16` (wlan0) |
| Own beacon dropped by fingerprint | works | works |
| Multicast query answered by unicast beacon to the query's source port | works, one answer | works, one answer |
| Subnet broadcast beacon and broadcast query, receiver that never joined the group | works | works, source `10.0.2.15`: the broadcast left through eth0, not wlan0 |
| Unicast beacon to the own interface address | works | works |
| Socket bound to the port that did not join the group gets no group traffic | measured: nothing received. This may come from Java turning off `IP_MULTICAST_ALL` on its sockets (not verified for Android libcore), so Rust sockets on Linux may behave differently | same |
| Multicast loopback while a `MulticastLock` is held (send and receive) | works | works |
| Works without a held `MulticastLock` | yes (the emulator does not filter) | yes |
| `MulticastLock` acquire, `isHeld`, release | works | works |
| Datagram socket bound to the Wi-Fi `Network` (`Network.bindSocket`, from API 22) | not bound (API below 22; the emulator has no Wi-Fi) | bound, no error |

### (b) Device to host through the emulator NAT, M on API 19 and API 37 (identical)

| Direction and transport | Result |
|---|---|
| Device unicast to `10.0.2.2:47001` | reaches the host peer (source `127.0.0.1`). The host's unicast reply reaches the device socket, source `10.0.2.2:47001`. Query and answer both work |
| Device subnet broadcast to `10.0.2.255:47001` | reaches the host peer as well (source `127.0.0.1`), and the host's unicast reply comes back. The emulator forwards broadcast to the host |
| Device multicast to `239.255.47.1:47001` | the host peer sees nothing, no reply |
| Host multicast to the group | the device sees nothing (4 s) |
| Host unicast to the device | only through `adb emu redir add udp:<port>:<port>`; arrives with source `10.0.2.2:<ephemeral>`. `adb forward` and `adb reverse` are TCP only |

### (c) `ACCESS_LOCAL_NETWORK` on API 37, M (targets 37 without the grant is `bare37`, or `permitted37` before `pm grant`)

| Case | targetSdk 37, not granted | targetSdk 37, granted | targetSdk 36, permission not declared |
|---|---|---|---|
| `checkSelfPermission` | denied | granted | reports granted |
| UDP send to the group | `IOException: sendto failed: EPERM (Operation not permitted)` | works | works |
| UDP send to the subnet broadcast | same `EPERM` | works | works |
| UDP send to a LAN unicast address (`10.0.2.2`) | same `EPERM` | works | works |
| UDP send to the device's own interface address | works | works | works |
| TCP connect to `10.0.2.2` | `SocketTimeoutException` after the 2 s limit: dropped silently, no `EPERM` | works | works |
| Inbound unicast from the host | not delivered; the reader thread raised no error (a reader failure is rethrown by the test receiver, so this is a silent drop) | delivered | delivered |
| `MulticastSocket` bind and `joinGroup` | works, no error | works | works |
| Loopback delivery of the own multicast beacon | not delivered (the send fails; the outcome is recorded next to the delivery result) | delivered | delivered |

Multicast, broadcast and LAN unicast are treated the same: every send fails at `sendto` with `EPERM`. The device's own address is exempt. The TCP connect to a public address (`8.8.8.8:53`) working without the grant comes from a one-off probe during development that is not in the suite and has no record in `results/`. Not run: the system permission dialog (no UI in these tests), see H1 below.

### (d) Two emulators, M on API 37 only

Both AVD instances with `-wifi-server-port` and `-wifi-client-port` share one virtual Wi-Fi: `wlan0` gets `10.0.2.16` and `10.0.2.17`. Sender on the first, receiver on the second, targetSdk 36. Multicast beacons and unicast beacons arrive (source `10.0.2.16`), subnet broadcast beacons do not. The broadcast showed source `10.0.2.15` in test (a), so it probably leaves through eth0 and slirp; binding the sender to the wlan0 address was not tried. API 19 has no virtio Wi-Fi, so it cannot take part. The test asserts exactly this set.

## Works in CI / Needs H1 on real Wi-Fi

Works in CI (emulators, no hardware):
- Beacon codec, own-fingerprint drop, group join on the located interface, unicast reply to a query, subnet broadcast fallback, unicast to the own address, on API 19 and API 37 (loopback).
- `MulticastLock` API calls (acquire, held, release) on API 19 and API 37.
- Binding datagram sockets to the Wi-Fi `Network` from API 22 (API 37 emulator).
- The API 37 local network rule: `EPERM` on every UDP send to group, broadcast or LAN unicast when targeting 37 without the grant, silent TCP drop, inbound drop, no restriction when targeting 36 or when granted. `pm grant` works for a declared permission.
- Emulator-to-host path: unicast both ways (host to device needs `adb emu redir`), broadcast device to host with replies. Not usable for CI of the real thing: multicast does not cross the NAT in either direction.
- Two API 37 emulators on one virtual Wi-Fi exchange multicast and unicast beacons.

Needs H1 on real Wi-Fi:
- Whether multicast reaches other devices through a real access point, per vendor and with client isolation or IGMP snooping.
- Whether the `MulticastLock` is required to receive multicast and broadcast, with the screen off and in power saving. The emulator receives without it, so the emulator proves nothing here (D: the platform documentation says many chipsets drop multicast without the lock).
- Subnet broadcast reaching real peers (the emulator pair did not pass it).
- Behaviour of `Network.bindSocket` and the interface choice on a phone with Wi-Fi and mobile data both up (the emulator has eth0 and wlan0 in the same subnet).
- The `ACCESS_LOCAL_NETWORK` runtime dialog, its wording, "Don't allow" and later revocation from Settings, and what a foreground service sees after revocation.
- API 19 to API 37 discovery between two real devices.

## Notes for Phase 1 code

- A failed send because of the missing permission is an `IOException` whose message contains `EPERM`. TCP fails by timeout instead, so the permission state must be checked before connecting, not inferred from the error.
- The emulator on API 37 has eth0 and wlan0 in one subnet. Pick `wlan*` explicitly, as `WifiInterfaceLocator` does; the broadcast still used eth0.
- A reader thread that answers queries must treat `IOException` after `close()` as the end of its loop, and must keep any other `IOException` and rethrow it to the caller (the test receiver does, from `awaitDatagram`, `awaitBeaconFrom` and `close()`), otherwise every "nothing arrived" assertion passes on a dead reader. The first version let the exception escape and crashed the instrumentation process once on API 37 (`SocketException: Socket closed` from `DatagramSocket.send`). It is fixed by catching `IOException` around the handler. A second delivery of the same query was not reproduced: the answer count stayed at one.
- With a host peer running, a broadcast query is answered by the local receiver and by the host peer. The tests wait for the reply of the expected fingerprint.

## Limits of this spike

- Emulators only; no real access point, so snooping, isolation and power saving are untested.
- API levels 20 to 36 were not run. `Network.bindSocket` is documented since API 21 and the spike uses API 22 as the brief says.
- The tests run in the app's own process under instrumentation; a foreground service and the Doze behaviour are not covered (see S4 for the service).
