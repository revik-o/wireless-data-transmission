# WP-0.S2a: Spike S2, Rust discovery beacons on Linux and Windows

- Owner agent: wdt-rust-engineer
- Lane: B desktop
- Path scope: `spikes/S2/desktop/` (its own Cargo project, not a member of the `desktop/` workspace)
- Tags: protocol, research
- Depends on: WP-0.4a (Rust versions), WP-0.S2b (Android half, uncommitted or committed; read its README for the results)
- Split of WP-0.S2: S2a Rust (this brief) and S2b Android. Both feed `docs/research/spike-S2-discovery.md`, which the orchestrator writes.

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit.

## Goal

Find out what the Rust side of WDT discovery needs on Linux and Windows. Check it against the Android half where the emulator allows.

## Spike S2 beacon contract (shared with WP-0.S2b)

- A beacon is one UDP datagram: the ASCII bytes `WDT-S2 `, then a JSON object `{"deviceName":"...","fingerprint":"<16 hex>","port":<tcp port>}`. A query is `WDT-S2 ?`. A peer answers a query with its beacon, sent unicast to the query's source address and port.
- Group `239.255.47.1`, port `47001`, TTL 1. Fallback: the subnet broadcast address, same port.
- A peer drops its own beacons by fingerprint.

## Scope

1. A binary `s2-peer` in `spikes/S2/desktop/` with `socket2`, following `docs/architecture/CROSS_LANGUAGE_NETWORKING.md` section 4. It must:
   - join the group per IPv4 interface with `join_multicast_v4(group, interface)`, set the TTL to 1, keep multicast loopback on, and set `SO_REUSEADDR` (plus `SO_REUSEPORT` on Linux) so that two peers can share port 47001 on one host;
   - send per interface (`set_multicast_if_v4`);
   - use the subnet broadcast fallback per interface;
   - send unicast replies;
   - drop its own beacons by fingerprint;
   - ignore `ConnectionReset` on UDP receive on Windows.

   Commands: `s2-peer listen --seconds <n>` prints every received beacon or query as one JSON line (source, kind, fingerprint, interface if known). `s2-peer announce --count <n> [--broadcast] [--query]`.

   Pick the interface enumeration crate after checking VERSION_BASELINE.md, or `if-addrs` at its latest stable version. Name it under NEW DEPENDENCIES.
2. Tests:
   - unit tests for the beacon encoding and parsing;
   - an integration test on Linux: two peers on one host, multicast beacon, query and unicast reply, own-beacon drop;
   - the same over the subnet broadcast fallback, where the host has a non-loopback interface.

   Tests that need a real interface skip with a printed reason when none exists, and never pass silently. Use the pattern from WP-0.5a: print `SKIPPED:` and return.
3. Linux network namespaces: if `ip netns` works without root on this host, run two peers in two namespaces over a veth pair as a second test. If it does not work, say so. Do not use sudo.
4. Android interop: on the API 37 emulator, using the S2b app or its host script (`spikes/S2/android/scripts/`), check that an emulator beacon sent unicast to `10.0.2.2:47001` reaches `s2-peer listen` on the host, and that a reply returns. Reuse the S2b README commands. This is optional if emulator time is too costly: then say so and cite S2b's Python host results.
5. Windows: the code must compile for `x86_64-pc-windows-msvc` (`cargo clippy --target x86_64-pc-windows-msvc`). Running it there waits for CI or checkpoint H1. List what needs H1: the firewall prompt, per-interface sending, and VPN or virtual adapters.
6. `spikes/S2/desktop/README.md` with the commands, results marked M (measured), D (documented) or H1 (needs real Wi-Fi), and a "Works in CI / Needs H1" section for the desktop side.

## Out of scope

The real WDT beacon format and its security (Phase 1, PROTOCOL.md), and changes to `desktop/` or `spikes/S2/android/`.

## Inputs to read

- `docs/architecture/CROSS_LANGUAGE_NETWORKING.md` section 4.
- `docs/architecture/DECISIONS.md` D-07 discovery points only (around lines 95 to 105).
- `spikes/S2/android/README.md`, the results sections only.
- `CLAUDE.md` code rules: no comments, full names, builder style for structs with three or more fields.

## Acceptance criteria

1. `cargo test`, `cargo clippy --all-targets -- -D warnings` and `cargo fmt --check` are clean in `spikes/S2/desktop/`, and Windows-target clippy passes.
2. The README results distinguish M, D and H1.
3. The style gate is clean on `spikes/S2/desktop`.

## Notes from the orchestrator

- Token budget rules: run each experiment once. Report in under 50 lines: CHANGED PATHS (`git add -N` new files, no `??`), COMMANDS RUN with results, RESULTS, "Works in CI / Needs H1", NEW DEPENDENCIES.
- Stop every process you start, by its process id. Remove any namespaces you create.

## Outcome (filled by the orchestrator after the commit)
