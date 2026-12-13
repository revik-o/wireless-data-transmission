# WP-0.4a: Desktop skeleton, Rust workspace and IPC contract

- Owner agent: wdt-rust-engineer
- Lane: B desktop
- Path scope: `desktop/` excluding `desktop/frontend/` and `desktop/src-tauri/` (both come later in WP-0.4b and WP-0.4c)
- Tags: none
- Depends on: WP-0.1 (e44a4ab), WP-0.2 (1beebb8), decisions D-38 to D-44 (47042fd)
- Size estimate: M

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. The engineer does not commit. The orchestrator commits after the reviews.

## Goal

`desktop/` is a Cargo workspace with every crate of ARCHITECTURE.md section 3 except `src-tauri` and the Phase 7 crates. Each crate builds and has a smoke test. `wdt-ipc-contract` exports the TypeScript bindings with specta, and tests prove that the committed bindings file is current and free of comments.

## Scope

- `desktop/Cargo.toml` workspace, Rust edition 2024, `rust-version` from VERSION_BASELINE.md, shared `[workspace.dependencies]`, `[workspace.lints]` with clippy pedantic where it does not fight the style rules, `rust-toolchain.toml` pinned to the baseline stable, `rustfmt.toml` if needed (without comments).
- Crates under `desktop/crates/`: `wdt-eventstream`, `wdt-protocol`, `wdt-crypto`, `wdt-session`, `wdt-discovery`, `wdt-transfer`, `wdt-simulation`, `wdt-storage`, `wdt-clipboard`, `wdt-telephony`, `wdt-shell-integration`, `wdt-window-chrome`, `wdt-node`, `wdt-cli`, `wdt-ipc-contract`. Not `wdt-quickshare` (Phase 7), not `wdt-relay` (removed, D-30). Each crate has one meaningful smoke test. Dependencies between crates only as ARCHITECTURE.md section 3 implies; no Tauri dependency anywhere in this WP.
- `wdt-cli`: a binary that prints its version with `--version` and has a test for it.
- `wdt-ipc-contract` (D-43):
  - Pins exactly `specta` 2.0.0-rc.29, `specta-serde` 0.0.16, `specta-typescript` 0.0.16.
  - One sample command argument, one result, one event payload and one Channel message type. Use at least one enum with struct variants carrying `#[serde(rename_all = "camelCase", rename_all_fields = "camelCase")]`.
  - The 64-bit number newtype: serialized as a JSON number, typed `number` in TypeScript, rejecting values above 2^53 − 1 on deserialize, with tests at the boundary.
  - Export to one file at `desktop/frontend/src/app/bridge/generated/ipc-contract.ts` with an empty framework prelude (single-file layout, `docs/research/binding-generator.md`). This is the only path under `desktop/frontend/` this WP may write.
  - Test 1 regenerates the bindings in memory and fails when they differ from the committed file.
  - Test 2 fails when the file contains `//` or `/*`.
  - Follow the reproducible spike in `docs/research/binding-generator.md`.
- `wdt-protocol` declares serde types with `rename_all_fields = "camelCase"` on enums with struct variants (CROSS_LANGUAGE_NETWORKING.md section 3), but no specta derives.
- Observer style per D-11 in `wdt-eventstream`: a minimal `subscribe()` returning a `Stream`, with a test.
- Builder style for any struct with three or more fields (CLAUDE.md rule 6).

## Out of scope

- `desktop/src-tauri/`: Tauri cannot build on this host (no WebKitGTK); it is WP-0.4c.
- `desktop/frontend/` except the single generated file above: that is WP-0.4b.
- Real protocol, crypto or transfer logic.
- Comments of any kind, including in `Cargo.toml` and TOML configuration (CLAUDE.md rule 1).

## Inputs to read

- `docs/style/CODING_STYLE.md`
- `docs/architecture/ARCHITECTURE.md` sections 3, 5, 6 and 10
- `docs/architecture/DECISIONS.md` D-11, D-30, D-31, D-38, D-43, D-44
- `docs/architecture/CROSS_LANGUAGE_NETWORKING.md` section 3 and the pitfalls list
- `docs/research/binding-generator.md` (the spike to reproduce)
- `docs/research/VERSION_BASELINE.md` (Rust crates)

## Acceptance criteria

1. `cd desktop && cargo test --workspace && cargo clippy --workspace --all-targets -- -D warnings && cargo fmt --all --check` passes.
2. The two `wdt-ipc-contract` binding tests pass. Deleting one field from a contract type makes test 1 fail (show it in the report, then restore the field).
3. `desktop/frontend/src/app/bridge/generated/ipc-contract.ts` exists, contains no comment markers, and shows camelCase field names for the struct variants.
4. `cargo run -p wdt-cli -- --version` prints the version.
5. `python3 tools/style-gate/style_gate.py check --changed --scope=desktop` passes.

## Required tests

- One smoke test per crate; the binding regeneration and comment guard tests; newtype boundary tests; eventstream subscribe test.
- Reliability: none.

## Commands to run

- `cd desktop && cargo test --workspace && cargo clippy --workspace --all-targets -- -D warnings && cargo fmt --all --check`
- `cd desktop && cargo run -p wdt-cli -- --version`
- `python3 tools/style-gate/style_gate.py check --changed --scope=desktop`

## Notes from the orchestrator

- The Android engineer works in `android/` in parallel and the researcher in `docs/research/`. Register new files with `git add --intent-to-add -- <path>` per path or folder inside `desktop/`; never run `git add -N .` over the whole tree.
- Clipboard, telephony and window-chrome crates may need OS libraries later. Keep their smoke tests free of OS dependencies so the workspace builds on this host without WebKitGTK or pkg-config.
- Report NEW DEPENDENCIES with exact versions for VERSION_BASELINE.md.

---

## Outcome (filled by the orchestrator after the commit)

- Commit SHA:
- CI run:
- Review rounds:
- Follow-ups created:
