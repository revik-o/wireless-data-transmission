# WP-1.3d: Rust fuzz targets, `wdt-eventstream` check, process hardening at start

- Owner agent: wdt-rust-engineer
- Lane: B (desktop)
- Path scope: `desktop/fuzz/` (new), `desktop/crates/wdt-eventstream/`, `desktop/crates/wdt-protocol/` and `desktop/crates/wdt-session/` (fuzz-finding fixes and their regression tests only), `desktop/src-tauri/src/` (process hardening call only), `desktop/Cargo.toml`, `desktop/Cargo.lock`
- Tags: protocol, security
- Depends on: WP-1.3g (78bea57)

## Scope (MASTER_PLAN WP-1.3: "fuzz targets for the record and control decoders; fuzz targets run for 10 minutes without findings")

1. Fuzz targets for: the record decoder, `ControlMessage::decode`, the `connectionIntent` decoder, the discovery datagram decoder and the QR URI parser. Seed corpora from `docs/protocol/vectors/` (generated at fuzz time, not copied into the repo). If the fuzz engine needs a nightly toolchain, that is a D-38 pin of kind 3 (exact version, build and test tool only): ask the orchestrator in your report before adding it; prefer an engine that runs on stable if it gives coverage-guided fuzzing. Keep the fuzz crate out of the workspace's normal build and out of `cargo deny`'s runtime graph.
2. Run each target for 10 minutes locally (corpus and artifacts under `~/.cache/wdt-fuzz`, never `/tmp`, which is nearly full). Any crash is a bug in the decoder: fix it inside `wdt-protocol` or `wdt-session` only if the fix is small, add the input as a regression test, and report it.
3. `wdt-eventstream`: confirm it matches ARCHITECTURE.md row and D-11, D-50 (one bounded broadcast per event type, capacity 64, `EventStreamLagged { skipped_event_count }`, `ObservableState` on `watch`). Add any missing tests; change code only where it deviates.
4. `ProcessHardening::apply()` is called at the start of `wdt-desktop`, before any identity key is loaded; failure is logged once and the app continues (Windows no-op). Test what can be tested.

## Acceptance

`cd desktop && cargo test --workspace && cargo clippy --workspace --all-targets -- -D warnings && cargo fmt --all --check`; the fuzz run log summary per target (executions, duration, findings); style gate clean. Report under 12 lines: CHANGED PATHS, fuzz results, commands, NEW DEPENDENCIES, pin requests.
