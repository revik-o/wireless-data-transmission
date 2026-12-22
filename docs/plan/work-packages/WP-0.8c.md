# WP-0.8c: Desktop cleanup: IPC names from one contract, one platform enum, test temp dirs, dead resize-border code

- Owner agent: wdt-rust-engineer
- Lane: B desktop
- Path scope: `desktop/` (crates, `src-tauri`, `frontend/src/app/bridge/`, `frontend/src/app/` where IPC names are used)
- Tags: none
- Depends on: Phase 0 exit (docs/plan/reviews/PHASE-0-EXIT.md), committed
- Size estimate: M (under 800 hand-written changed lines)

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the review.

## Goal

Four findings of the Phase 0 whole-phase review (D4, D5, X1, X3) are resolved.

## Scope

1. D4, IPC names in one place: Rust and TypeScript keep the IPC command and event names by hand, and they already differ.
   - `frontend/src/app/bridge/ipc-command-names.ts` has `send_files`, which Rust does not have, and lacks `get_application_information`.
   - `ipc-event-names.ts` has `transfer-state-changed`, which `ipc_event_names.rs` lacks.
   - Fix: move the command and event names into `wdt-ipc-contract` and export them into the generated `ipc-contract.ts` (the existing specta export). The frontend imports them from the generated file. Names not implemented yet stay, explicitly marked provisional in one place, so the generator still emits them and tests know which ones have no handler.
   - Add a test that fails if a registered Tauri command or emitted event is missing from the contract, or the contract names one with no handler and no provisional mark.
2. X3: `get_application_information` is registered and permitted, but nothing in the frontend calls it.
   - Check `docs/architecture/DECISIONS.md` and the WP-0.4 briefs for its intended use (about dialog, version display).
   - If a planned feature needs it, keep it, mark it provisional with the owning WP, and report.
   - If nothing needs it, remove the command, its permission (`src-tauri/capabilities/main-window.json`) and its tests. Then report that `tools/package-check/release-policy.json` must drop the permission. That file is lane E and needs a security review, so do not edit it; the orchestrator schedules it.
3. D5, one platform enum:
   - `crates/wdt-shell-integration/src/desktop_platform.rs` (`DesktopPlatform`) and the `cfg!` in `src-tauri/src/application_information_command.rs:4` (`ApplicationPlatform`) both detect the platform.
   - Keep one enum, in the lowest crate that both can depend on without a cycle, with a `current()` constructor, and delete the other.
4. D5, test temp dirs: six hand-written temp-dir test helpers, none of which cleans up: `settings_file.rs:117`, `startup_trace_file.rs:37`, `regular_file_opening.rs:40`, `windows_symbolic_link.rs:34`, `startup_marks.rs:215`, `startup_sequence.rs:115`.
   - Use the `tempfile` crate as a dev-dependency (check its latest stable version and license against `desktop/deny.toml`; report it under NEW DEPENDENCIES), or one shared `#[cfg(test)]` helper that removes its directory on drop.
   - Prefer `tempfile` (KISS).
5. X1, dead code: delete `crates/wdt-window-chrome/src/resize_border_hit_test.rs` and `resize_border_region.rs`, and their tests and exports. They contradict D-65 point 4: Windows keeps tao's resize border, and Linux handles are drawn in the page.

## Out of scope

- The naming items N1 and N2 (FU-66), moving file-safety code to a crate (S2), anything in `tools/` or `.github/`.

## Acceptance criteria

1. `cd desktop && cargo test --workspace && cargo clippy --workspace --all-targets -- -D warnings && cargo fmt --all --check` pass.
2. `cd desktop/frontend && npm run lint && npm test && npm run e2e` pass. The generated `ipc-contract.ts` is regenerated and committed, and it is not stale.
3. The new contract test exists and fails on a deliberate mismatch. Prove this with a scratch edit, then revert it.
4. `cd desktop && cargo deny --locked check` passes.
5. The style gate is clean on `desktop`.

## Notes from the orchestrator

- Report under 25 lines: CHANGED PATHS, commands with results, NEW DEPENDENCIES, what happened to `get_application_information`, and SHARED FILE CHANGES PROPOSED.
