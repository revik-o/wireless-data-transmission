# Spike S4, desktop: Rust telephony client against a mocked PipeWire bus (WP-0.S4c)

Question: can a zbus client follow and control hands-free calls through PipeWire's `org.pipewire.Telephony` without a phone? Answer: yes, against a mock on a private bus. The real service on this host answered every read-only call the probe makes; the call objects need a connected phone and stay for checkpoint H3.

Research note: `docs/research/spike-S4-calls.md`. Brief: `docs/plan/work-packages/WP-0.S4c.md`. This is a standalone Cargo project with its own `[workspace]`, not a member of `desktop/`.

## Commands

```text
cd spikes/S4/desktop
cargo test
cargo clippy --all-targets -- -D warnings
cargo fmt --check
cargo run --bin s4-telephony-probe
```

Needs `dbus-daemon` on the path (tested with 1.16.6). Tests never touch the user session bus: each test starts its own `dbus-daemon --config-file=<temporary directory>/bus.conf --nofork --print-address`, keeps the child handle (so only that process id is killed), and removes the directory afterwards.

## Layout

| Path | Responsibility |
|---|---|
| `src/client.rs` | `TelephonyClient`: `connect`, `connect_session`, `subscribe()` (a `Stream` of `TelephonyEvent`), `answer`, `hang_up`, `service_owner`, `audio_gateway_paths`, `introspect_manager` |
| `src/watcher.rs` | One task per subscription: name owner changes, one match rule on the manager path namespace, initial snapshot with `GetModems` and `GetManagedObjects` |
| `src/observation.rs` | Parses the five signals into typed observations |
| `src/tracker.rs` | Pure state machine: observations to events, with deduplication (unit tested without a bus) |
| `src/error.rs` | `TelephonyError`; maps `InvalidState` in both wire forms |
| `src/mock/` | Mock `org.pipewire.Telephony` service (test support, same crate) |
| `src/bin/probe.rs` | Read-only probe for the real session bus |
| `tests/` | Scenarios on a private bus; `tests/support/` starts and stops the daemon |

## What each test proves

| Test | Proves |
|---|---|
| `service_appearing_after_the_client_started_is_reported` | Quiet before the service exists, then `ServiceAppeared` on the same stream (so the path was alive) |
| `incoming_call_is_reported_once_with_number_and_state` | `AudioGatewayAdded` then `CallAdded` with `LineIdentification` and `incoming`; the mock sends both `ModemAdded` and `InterfacesAdded`, the client reports the gateway once |
| `subscribing_after_the_service_filled_up_replays_the_current_state` | A late subscriber gets `ServiceAppeared`, the gateway and the call from the snapshot, nothing twice |
| `answer_moves_the_call_to_active` | `Answer()` leads to a `PropertiesChanged` that arrives as `CallStateChanged(active)` |
| `answering_an_active_call_fails_with_invalid_state_*` (two) | `InvalidState` is typed whether it arrives under its own error name or as `org.freedesktop.DBus.Error.Failed` carrying the text |
| `a_bus_failure_is_not_mistaken_for_invalid_state` | Other failures stay `TelephonyError::Bus` |
| `hang_up_ends_and_removes_the_call` | `Hangup()` gives `CallStateChanged(disconnected)` then `CallRemoved`; the gateway can be removed afterwards |
| `state_change_by_the_phone_is_reported` | A change not caused by this client (held) is reported |
| `audio_gateway_removal_reports_its_calls_then_itself` | The mock removes only the gateway (call objects stay served, like a phone dropping); the client reports `CallRemoved` for the gateway's calls, then `AudioGatewayRemoved` |
| `service_disappearing_is_reported_and_its_return_is_reported_again` | `ServiceGone`, then silence, then `ServiceAppeared` when a new owner takes the name |
| `watcher_stays_idle_after_the_service_is_gone` (own test binary) | No busy loop: at most 20 clock ticks of process CPU in a 2 s window after the service left |
| `listing_modems_uses_the_dictionary_shape_of_the_real_service` | The mock keeps the real `GetModems` shape `a{oa{sv}}` |
| `private_bus_is_a_separate_daemon_...` | The private address differs from the session address, the daemon starts and stops by its own process id |
| unit tests (tracker, call state, introspection) | Deduplication, ordering, state mapping, interface name parsing |

The mock covers what the client uses: `org.ofono.Manager` (`GetModems`, `ModemAdded`, `ModemRemoved`), `ObjectManager` on the manager and each gateway, `AudioGateway1` (`Address`), `Call1` (`Answer`, `Hangup`, `State`, `LineIdentification`, `Multiparty`). It does not serve `Dial`, `SwapCalls`, the transport object or the ofono `VoiceCall` copies.

## Finding against the research note

The real service on this host (PipeWire 1.4.2) declares `GetModems` as `a{oa{sv}}` (a dictionary), not the ofono `a(oa{sv})`. A first client written from the ofono shape failed with "Signature mismatch" on the real bus; the mock and the proxy now use the dictionary. The note's interface section does not give this signature.

## Probe output on this host

Run on 2026-12-21, user session bus, PipeWire 1.4.2, no phone connected. Calls made: `GetNameOwner`, `GetModems`, `Introspect`. Nothing else.

```text
org.pipewire.Telephony present=true owner=:1.11
GetModems count=0
Introspect interface=org.ofono.Manager
Introspect interface=org.freedesktop.DBus.ObjectManager
Introspect interface=org.freedesktop.DBus.Introspectable
```

## zbus

zbus 6.8.0 (newest stable, 2026-12-19; `VERSION_BASELINE.md` still lists 6.6.0), `default-features = false`, features `tokio`, `proxy`, `service`, `object-manager`. tokio 1.55.0 and bon 3.11.0 resolved from the lock file (the baseline lists 1.54.2 and 3.10.3).

API notes: no `blocking` module; `connection::Builder` methods (`address`, `serve_at`, `name`) and proxy builder methods (`destination`, `path`) return the builder and report errors at `build()`, but `MatchRule::builder()...build()` returns a `Result`; `zbus::zvariant::{OwnedObjectPath, ObjectPath, OwnedValue, Value}` are deprecated aliases for `zbus::{OwnedObjectPath, ObjectPath, OwnedVariant, Variant}`; `ObjectServer::at` emits `InterfacesAdded` through the nearest ancestor `ObjectManager`, so the mock registers the manager first.

## What the production crate (WP-6.3) should take over

- The split watcher (I/O), observation parser and tracker (pure state), so the state machine stays unit testable.
- One subscription per `subscribe()` with a snapshot first and a bounded queue; dropping the stream ends the task.
- Filtering signals by the unique name that owns the well-known name, (not tested: a match rule with the well-known name as sender).
- Deduplication of `ModemAdded` and `InterfacesAdded` (the real service sends both forms), and emitting calls before their gateway on removal.
- A failed snapshot is ignored when the service has left in the meantime (the owner change follows); any other failure is surfaced as `WatcherFailed` instead of ending the stream silently.
- The typed `InvalidState` mapping for both wire forms.
- The mock, moved to a `testing` module, plus a contract test against the XML embedded in `libspa-bluez5.so` where installed.
- Snapshot ordering: signals that arrive while the snapshot is read are applied after it, so state can be briefly stale; the tracker's deduplication makes this safe, but WP-6.3 should decide whether to apply them before the snapshot result instead.
- The signal `MessageStream` is created with the default queue limit (`None`). Its overflow behaviour under a burst of signals was not examined; WP-6.3 should set `max_queued` deliberately and test a burst.
- Owner changes are decided by a pure function (`owner_decision.rs`) that ignores stale or duplicate `NameOwnerChanged` signals queued before the first owner lookup, and treats a failed snapshot as harmless unless the announced owner is still the owner.
- Behind a trait so a BlueZ `org.bluez.Telephony1` backend can be added.

## Rows that stay for checkpoint H3 (Linux, real phone)

- A phone paired and connected over HFP creates `ag0` and call objects, and their property shapes match the mock (`LineIdentification` `withheld`, `Name`, `IncomingLine`, `waiting`, `held`).
- Whether the real service sends `InterfacesAdded` for calls on the gateway path, on the manager path, or both (the client reads any path under the namespace).
- `Answer` and `Hangup` on a real call, and the real error name for `InvalidState`.
- Audio routing to the computer, SCO transport, `RejectSCO`.
- Number normalisation against the number the phone sends over the WDT channel.
- Behaviour when the Bluetooth link drops mid-call.
