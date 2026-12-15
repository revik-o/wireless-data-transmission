# WP-0.S2b: Spike S2, Android discovery sockets and the API 37 local network permission

- Owner agent: wdt-android-engineer
- Lane: A Android
- Path scope: `spikes/S2/android/` (its own Gradle project like `spikes/S4/android/`, not part of `android/`)
- Tags: protocol, research
- Depends on: WP-0.3 (Android skeleton and versions)
- Split of WP-0.S2: S2a Rust beacons on Linux and Windows (lane B, later); S2b Android (this brief). Both write their findings into `docs/research/spike-S2-discovery.md`, through their reports; the orchestrator merges the two halves.

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit.

## Goal

Find out, on the API 19 and API 37 emulators, what works for WDT discovery and what can only be checked on real Wi-Fi at checkpoint H1:
- UDP multicast to `239.255.47.1:47001`, TTL 1;
- the subnet broadcast fallback on the same port;
- unicast replies;
- `MulticastLock`;
- the Android 17 (API 37) `ACCESS_LOCAL_NETWORK` runtime permission.

## Spike S2 beacon contract (shared with WP-0.S2a)

- A beacon is one UDP datagram: the ASCII bytes `WDT-S2 `, then a JSON object `{"deviceName":"...","fingerprint":"<16 hex>","port":<tcp port>}`. A query is `WDT-S2 ?`. A peer answers a query with its beacon, sent unicast to the query's source address and port.
- Group `239.255.47.1`, port `47001`, TTL 1. Fallback: the subnet broadcast address, same port.
- A peer drops its own beacons by fingerprint.

## Scope

1. A small app in `spikes/S2/android/`, minSdk 19, targetSdk 37, with three product flavors or build types if needed:
   - one that targets 37 and declares `ACCESS_LOCAL_NETWORK`;
   - one that targets 37 without the permission;
   - one targeting 36 for the implicit-access comparison.
   It runs a beacon sender and receiver with `MulticastSocket` (join on the Wi-Fi interface), a broadcast fallback, unicast replies, and `WifiManager.MulticastLock` held while discovering. Datagram sockets are bound to the Wi-Fi network from API 22 where the emulator allows it.
2. Instrumented tests on the API 19 AVD `WDT_API_19` and the API 37 AVD `Medium_Phone_API_37.0`:
   - (a) the app's own sender and receiver on the same device (loopback through the multicast group);
   - (b) device to host: a tiny host peer in `spikes/S2/android/scripts/` (Python 3, standard library) that sends and answers beacons. Find out what the emulator's NAT passes (multicast probably not, unicast through `10.0.2.2` and `adb forward` or `redir` probably yes), and report exactly what reaches which side.
   - (c) on API 37: socket calls to a LAN address without `ACCESS_LOCAL_NETWORK` granted are blocked, and with it granted they work. Record the exact exception or error, and whether multicast, broadcast and unicast are treated differently. Also record the targetSdk 36 behaviour.
   - (d) whether two emulators can see each other's multicast. Try it if it is cheap; otherwise say why not.
3. `spikes/S2/android/README.md`: the commands, the results per API level, and a section "Works in CI" against "Needs H1 on real Wi-Fi", which the orchestrator copies into `docs/research/spike-S2-discovery.md`.
4. Clean-up: the scripts restore any `adb forward` or `adb reverse` they set and stop the host peer by its process id.

## Out of scope

The real WDT beacon format and its security (Phase 1, PROTOCOL.md), the Rust side (WP-0.S2a), and changes to `android/`.

## Inputs to read

- `docs/architecture/CROSS_LANGUAGE_NETWORKING.md` section 4 (sockets side by side).
- `docs/architecture/DECISIONS.md` D-07 discovery points only (around lines 95 to 105).
- `docs/architecture/ANDROID_PLATFORM_MATRIX.md` row "Local network access".
- `spikes/S4/android/` for the project layout, Gradle wrapper and AVD scripts used last time.
- `CLAUDE.md` code rules: no comments, full names, named lambda parameters.

## Acceptance criteria

1. Instrumented tests (a) and (c) run on both AVDs; (b) runs and reports what passes the NAT; (d) is tried or explained.
2. The README results distinguish measured on an emulator, taken from documentation, and needs H1.
3. The style gate is clean on `spikes/S2/android`.

## Notes from the orchestrator

- Token budget rules (`docs/plan/STATUS.md`): run each instrumented phase once per AVD. Report in under 60 lines: CHANGED PATHS (`git add -N` new files, no `??`), COMMANDS RUN with results, the RESULTS table per API level, and the "Works in CI / Needs H1" text.
- Stop the emulators and host processes you start, by process id.

## Outcome (filled by the orchestrator after the commit)
