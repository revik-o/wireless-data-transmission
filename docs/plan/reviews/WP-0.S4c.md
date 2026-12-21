# WP-0.S4c reviews

## Engineer report, round 0 (summary, 2026-12-21)

- Rust client for `org.pipewire.Telephony` in `spikes/S4/desktop/`: `TelephonyClient::subscribe()` returns a `Stream` (snapshot, then name owner changes, `ModemAdded`/`ModemRemoved`, `InterfacesAdded`/`InterfacesRemoved`, `PropertiesChanged`); `answer` and `hang_up` on `Call1`; `InvalidState` typed in both error forms. zbus mock service; read-only probe binary.
- Tests: 11 unit, 13 scenarios, 1 idle test on a private `dbus-daemon` (child killed by handle, `/proc/<pid>` gone asserted); 25 pass, 8 extra full runs without failure. clippy, fmt clean; `#![forbid(unsafe_code)]`. Real style gate (scratch config without `spikes/**`): 23 files, no problems.
- Probe on this host: service present, `GetModems` count 0.
- Findings: real PipeWire 1.4.2 `GetModems` signature is `a{oa{sv}}`, not ofono's `a(oa{sv})` (pinned by a test); zbus resolves to 6.8.0 (baseline 6.6.0), tokio 1.55.0, bon 3.11.0; about 1690 lines, over the M estimate.
- Dependencies (spike only): zbus 6.8.0, tokio 1.55.0, tokio-stream 0.1.19, futures 0.3.34, thiserror 2.0.21, bon 3.11.0.

## wdt-code-reviewer, round 1

Verdict: REQUEST_CHANGES

Blocking:
- `src/watcher.rs:43-56` and `:97` name-owner races: (a) the subscription starts before `current_owner`, so a queued `NameOwnerChanged("" -> X)` after X was announced gives a false `ServiceGone`, a reset and duplicate `ServiceAppeared`/`CallAdded`; (b) a failed snapshot is ignored only when the name has no owner, so if a new owner already took the name the stream ends with `WatcherFailed`. Fix: ignore a change whose `new_owner` equals the tracked owner or whose `old_owner` does not match; treat a failed snapshot as harmless whenever the current owner differs from the announced one. Put both decisions in a pure function with unit tests (duplicate appearance ignored; X -> Y gives Gone then Appeared; failure with owner gone; failure with owner replaced).

Non-blocking:
- `watcher.rs:58-73` signals queued during a snapshot apply afterwards (stale state briefly); note for WP-6.3.
- `watcher.rs:34` `MessageStream` queue limit and overflow behaviour unexamined; open question for WP-6.3.
- `tests/scenarios.rs:250-282` mock removes calls before the gateway, so the cascade is proven only by `tracker.rs:478`; README row overclaims.
- `tests/scenarios.rs:97,161,233,265` discard the first three events unchecked; assert them.
- `src/mock/call.rs:63-79` `hangup` leaves the path in `MockTelephonyService.calls`; later `remove_audio_gateway` (`service.rs:222`) would fail.
- `tests/support/private_bus.rs:33` `--session` loads session.conf (122 activatable services); use a minimal `--config-file` without service directories.
- Builder rule: struct literals with 3+ fields at `mock/service.rs:184`, `:252`, `tests/support/private_bus.rs:49`.
- DRY: owner lookup in `client.rs:41-47` and `watcher.rs:78-84`; modem path sorting `client.rs:52`, `watcher.rs:114`; prefix match `tracker.rs:161`, `mock/service.rs:72`.
- Names: `stdout` at `private_bus.rs:37`; `CLOCK_TICKS_PER_SECOND` unused in the calculation (`tests/service_loss_idle.rs:10`).
- `src/error.rs:30-33` `FDO(Failed)` branch is dead.

## Engineer report, fix round 1 (summary, 2026-12-21)

- Blocking fixed: new `src/owner_decision.rs` with `classify_owner_change` (Ignore, Appeared, Disappeared, Replaced; ignores stale `old` and duplicate `new`) and `snapshot_failure_is_harmless` (harmless unless the announced owner is still the owner); 9 unit tests; `watcher.rs` follows them.
- Non-blocking fixed: `expect_initial_state` asserts the first events; mock `remove_audio_gateway` leaves calls served so the scenario proves the cascade end to end; mock `calls` list removed; private daemon uses a minimal `--config-file`; bon builders for `MockCall`, `MockTelephonyService`, `PrivateBus`; DRY via `service_owner::current_owner`, `proxy::list_modem_paths`, `object_paths::is_below` (also fixes `ag1` matching `ag10`); `standard_output`; `CLOCK_TICKS_PER_SECOND` used; README WP-6.3 notes.
- Not changed: the `FDO(Failed)` branch is live: removing it failed `answering_an_active_call_fails_with_invalid_state_when_failed_carries_the_text` (`src/error.rs:26-29`).
- Commands: 36 tests pass (plus 6 repeated runs), clippy, fmt clean; real style gate 26 files, no problems.

## wdt-code-reviewer, round 2 (confirmation)

Verdict: APPROVE

- `owner_decision.rs:9-23` and `watcher.rs:142-166`: race (a) closed (queued `"" -> X` after announcement ignored; leave inside the window ignored; X -> Y gives Gone, reset, Appeared). `snapshot_failure_is_harmless` (`owner_decision.rs:25-27`, applied at `watcher.rs:199-207`) closes race (b). 9 unit tests cover every branch.
- `FDO(Failed)` branch is live: zbus 6.8.0 converts error replies through `fdo::Error`; round 1 note withdrawn.
- Non-blocking items done: `object_paths::is_below` (fixes `ag1`/`ag10`), shared `sorted` and `current_owner`, mock keeps calls served after gateway removal so the cascade is proven over a real bus, minimal daemon config, `expect_initial_state`, builders, names; no comments.
- Remaining note: the mock leaving calls served after gateway removal is a deliberate test device (the real service probably removes them first); worth a README line.

## Outcome

Approved by wdt-code-reviewer round 2. Security review not run: spike code with no shipped surface (as for WP-0.S2b, WP-0.S6).
