# WP-0.S4c: Spike S4, Rust telephony client against a mocked PipeWire bus

- Owner agent: wdt-rust-engineer
- Lane: B desktop
- Path scope: `spikes/S4/desktop/` only (its own Cargo project with its own `[workspace]`, not a member of the `desktop/` workspace)
- Tags: research
- Depends on: WP-0.4 (desktop skeleton, zbus version in VERSION_BASELINE.md), WP-0.S4b (research), both committed
- Size estimate: M (under 800 changed lines)

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the reviews.

## Goal

Prove that a Rust client written with zbus can follow and control hands-free calls through PipeWire's `org.pipewire.Telephony` service, without a phone, against a mock service on a private D-Bus daemon. The result is the prototype of the Linux part of the future `wdt-telephony` crate (WP-6.3) and the Linux "M" cells in `docs/research/spike-S4-calls.md`.

## Scope

1. A library module that:
   - watches for `org.pipewire.Telephony` appearing and disappearing on a given session bus (name owner changes);
   - lists modems with `org.ofono.Manager.GetModems` and follows `ModemAdded`, `ModemRemoved`, `org.freedesktop.DBus.ObjectManager` `InterfacesAdded` and `InterfacesRemoved`, and `PropertiesChanged` on audio gateway and call objects;
   - exposes the result in observer style (CLAUDE.md rule 5): `subscribe()` returns a Rust `Stream` of typed call events (audio gateway added or removed, call added with its line identification and state, call state changed, call removed, service gone);
   - offers `answer(call)` and `hang_up(call)` on `org.pipewire.Telephony.Call1`, and maps `org.pipewire.Telephony.Error.InvalidState` (also when it arrives as `org.freedesktop.DBus.Error.Failed` carrying that text) to a typed error.
   Use the interface exactly as `docs/research/spike-S4-calls.md` section "PipeWire `org.pipewire.Telephony`" describes it from the 1.4.2 introspection XML. Where the README and the XML disagree, follow the XML, as that note says.
2. A mock `org.pipewire.Telephony` service written with zbus in the same project (test support or a separate binary). It must be able to add and remove an audio gateway, add an incoming call, change its state, and reject `Answer` when the state is not `incoming`.
3. Tests that start their own private `dbus-daemon --session --print-address` (or `--address=unix:path=<temp dir>/bus`) in a temporary directory, run mock and client on it, and stop that daemon by its process id afterwards. Cover: service appears after the client starts; incoming call seen with number and state; answer moves the call to `active`; answer on an active call gives the typed InvalidState error; hang up removes the call; audio gateway removed; service disappears (stream reports it, no panic, no busy loop).
4. A read-only probe binary that prints whether `org.pipewire.Telephony` is present on the real user session bus and what `GetModems` returns. It may call only `GetModems`, `Introspect` and property reads. No state-changing call on the real bus, ever.
5. `spikes/S4/desktop/README.md`: commands, what each test proves, the probe output on this host, the zbus version and features, a short list of what the production crate (WP-6.3) should take over, and the Linux rows that stay for checkpoint H3 (real phone over Bluetooth, audio routing).

## Out of scope

- Audio routing, SCO, WirePlumber configuration changes, BlueZ `org.bluez.Telephony1`, Windows, Android, the `desktop/` workspace and its `wdt-telephony` crate.
- Any change to the owner's PipeWire, WirePlumber or D-Bus configuration.

## Inputs to read

- `docs/style/CODING_STYLE.md` (always)
- `docs/research/spike-S4-calls.md` sections "Summary", "PipeWire `org.pipewire.Telephony`" and "Testing without a phone"
- `docs/features/CALLS.md` section "Linux hands-free" and the test note near line 92
- `docs/research/VERSION_BASELINE.md` rows for `zbus` and `futures` crates
- `docs/architecture/DECISIONS.md` D-50 (observer style in Rust) and D-59 (`unsafe` rules: none here)
- `docs/knowledge/LESSONS_LEARNED.md` (the spike and private session lines)

## Acceptance criteria

1. `cargo test` runs every scenario of scope item 3 against the mock on a private daemon and passes; no test touches the user session bus.
2. The client exposes events as a `Stream`; no polling loop.
3. The probe runs on this host and its output is recorded in the README.
4. `cargo clippy --all-targets -- -D warnings` and `cargo fmt --check` are clean; no `unsafe`.
5. No comments and full names everywhere, checked for real (see notes).

## Required tests

- Integration tests on a private `dbus-daemon` as listed in scope item 3. A test that expects "nothing arrived" must first prove that the path was alive (LESSONS_LEARNED, WP-0.S2).
- Reliability: none.

## Commands to run

- `cd spikes/S4/desktop && cargo test && cargo clippy --all-targets -- -D warnings && cargo fmt --check`
- Style gate for real on spike code: the configured gate excludes `spikes/**`, so install `tools/style-gate/requirements.txt` into the scratchpad, copy `tools/style-gate/configuration.json` to the scratchpad without the `spikes/**` exclusion, and run the gate with that copy on `spikes/S4/desktop`. Never edit the repository configuration. Report the real number of files checked.

## Notes from the orchestrator

- Never use the owner's session bus for the mock and never kill processes you did not start. Stop only the daemon and processes whose process id you recorded.
- `spikes/S4/android/` belongs to WP-0.S4a and is committed; do not touch it.
- zbus 6.6.0 has no `blocking` module (spike S6 finding); use the async API.
- Report under 80 lines: commands with results, CHANGED PATHS, NEW DEPENDENCIES (name, exact version, license), SHARED FILE CHANGES PROPOSED (for example the Linux cells of spike-S4-calls.md). Mark new files with `git add -N` so none stays `??`.

---

## Outcome (filled by the orchestrator after the commit)

- Commit SHA:
- CI run:
- Review rounds:
- Follow-ups created:
