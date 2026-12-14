# WP-0.4c: Desktop skeleton, Tauri app with the D-57 startup order and the IPC round trip

- Owner agent: wdt-rust-engineer
- Lane: B desktop
- Path scope: `desktop/src-tauri/` (new), `desktop/Cargo.toml` and `desktop/Cargo.lock` (workspace member), `desktop/crates/wdt-ipc-contract/` (readiness and round-trip types, regenerated bindings in `desktop/frontend/src/app/bridge/generated/ipc-contract.ts`), `desktop/crates/wdt-window-chrome/` (skeleton only), `desktop/crates/wdt-platform-clock/` (D-59, added 2026-12-15), `desktop/README.md`
- Tags: none (the IPC capability file is reviewed for least privilege by the code reviewer)
- Depends on: WP-0.4a, WP-0.4b, WP-0.4d (committed); D-57 as amended by FU-21
- Size estimate: M

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. The engineer does not commit. The orchestrator commits after the reviews.

## Goal

The desktop app starts as D-57 prescribes. The main window appears at once on the canvas color with the saved geometry, and the language is in its start URL. A stand-in node starts behind a readiness state. A typed command round trip and a typed Channel round trip work between Rust and the Angular app. Startup marks are written when `WDT_STARTUP_TRACE` is set. The in-window splash and the frontend handover are WP-0.4f; this WP gives them everything they need from Rust.

## Scope

- `desktop/src-tauri/`, the Tauri 2 app at the baseline versions (Tauri `=2.13.1`, `tauri-build =2.8.1`; see VERSION_BASELINE.md), as a workspace member that builds the Angular app from `desktop/frontend/`.
- **Startup order (D-57):**
  - Before the window, only three things run: command-line parsing, the single-instance check (`tauri-plugin-single-instance`, version per the baseline or the researcher), and one settings read. Settings live in a small JSON file in the app config folder, holding window geometry and language and nothing else yet. A missing or corrupt file falls back to defaults.
  - Then the main window is created in code in `setup`, not in `tauri.conf.json` and never inside a synchronous command or event handler (the builder deadlocks there on Windows), with the saved geometry, `decorations: false`, `background_color` set to the canvas color, and `WebviewUrl::App("index.html?language=<en|ru|uk>")`.
  - Everything else runs after the window.
- **Readiness state:** `starting`, `ready` or `failed`, with a failure reason. It is exposed as an IPC event or Channel, plus a query command for the current state, typed in `wdt-ipc-contract`.
  - A stand-in node task moves to `ready` after its (trivial) start.
  - A test hook, an environment variable read only in debug builds, makes it delay or fail, so WP-0.4f and WP-0.4e can test the slow and failed paths.
  - A 20-second watchdog shows a native dialog if readiness is still `starting`, or if the frontend has not reported that it rendered. The command for that report is part of this WP.
- **IPC round trip,** typed by `wdt-ipc-contract` (D-43, D-49):
  - one command, for example `get_application_information`, returning version and platform;
  - one Channel command that streams a few typed progress events and completes, the stand-in for `watch_transfer_progress`.
  - Confirm or rename the provisional IPC names `send_files`, `watch_transfer_progress` and `transfer-state-changed` in your report. Do not implement transfers.
  - Regenerate the bindings. The WP-0.4d guards must stay green.
- **Capabilities:** a least-privilege capability file. It grants only what the skeleton uses: `core:window:allow-start-dragging` for the drag regions (`data-tauri-drag-region="deep"`), `allow-internal-toggle-maximize`, `allow-toggle-maximize` for the title bar's own double-click handler, minimize, close, the WP-0.4c commands and the event. List every permission in your report with its reason.
- **Content security policy:** strict, as D-57 point 6 and DESKTOP_STARTUP.md describe. No `unsafe-inline`, so Tauri's style nonce and script hashes apply. No remote origins. A development policy without the nonce for `cargo tauri dev` (D-57).
- **Startup marks (D-57 point 11, PERFORMANCE.md DS1 to DS4):** when `WDT_STARTUP_TRACE` is set, write monotonic timestamps read through the platform clock call (`clock_gettime(CLOCK_MONOTONIC)` on Linux, `QueryPerformanceCounter` on Windows), never Rust `Instant`.
  - Rust marks: `processEntered`, `settingsRead`, `windowCreated`, `pageLoadStarted` (content started to arrive) and `nodeReady`.
  - Frontend marks, received through a command: `translationsLoaded`, `applicationBootstrapped`, `titleBarRendered` and `mainInterfaceInteractive`.
  - A command takes the first contentful paint report as two numbers (`startTime` and `performance.now()`), and Rust places the paint at its arrival time minus the difference.
  - A command takes content security policy violations and writes them as `contentSecurityPolicyViolation` entries.
  - The output is JSON lines in a file whose path is given by the variable.
- **Canvas color:** one Rust constant, with a test that it equals `bg/canvas` (dark theme) in `design/tokens.json`. WP-0.4f adds the same test for `index.html`.
- **`desktop/crates/wdt-window-chrome`:** skeleton only. A public type for the title bar button layout, with a unit test. No Windows overlay window and no gdk calls yet; WP-0.S6 and WP-3.1 do those.
- **`desktop/README.md`:**
  - the prerequisites from `docs/research/DEVELOPER_PREREQUISITES.md` for Debian, Arch Linux, Fedora and Windows, with a line saying which platforms were actually built (only Debian 13 so far);
  - the commands `cargo tauri dev` and `cargo tauri build`, and the `WDT_STARTUP_TRACE` variable.

## Out of scope

- The splash markup in `index.html`, the Angular title bar, `ngCspNonce`, the splash handover and the failure view. WP-0.4f does these. Do not edit `desktop/frontend/` except the generated bindings file.
- Tray, notifications, deep links, Fluent strings, `wdt-sleep-prevention`. These are WP-3.x.
- The root README and CI. WP-0.5 does both.
- The performance lab, which is WP-0.4e.

## Inputs to read

- `docs/style/CODING_STYLE.md`
- `docs/architecture/DECISIONS.md` D-31, D-43, D-46, D-48, D-49, D-57, D-58
- `docs/architecture/ARCHITECTURE.md` sections 3 and 5
- `docs/architecture/PERFORMANCE.md`, the startup marks and DS1 to DS5
- `docs/research/DESKTOP_STARTUP.md`, which is binding for the Tauri facts
- `docs/research/DEVELOPER_PREREQUISITES.md`
- `docs/research/VERSION_BASELINE.md`
- `docs/plan/work-packages/WP-0.4a.md`, `WP-0.4b.md` and `WP-0.4d.md`, plus their reviews
- `docs/knowledge/LESSONS_LEARNED.md`

## Acceptance criteria

1. `cd desktop && cargo tauri build --debug` builds on this host. `cargo tauri dev` opens the window on the canvas color, with the language from settings in the URL. Show the URL from a debug log.
2. With `WDT_STARTUP_TRACE` set, 5 starts each write the Rust marks in order. Report the median gaps.
3. The command and Channel round trips are covered by Rust tests, through the Tauri mock runtime or the command functions, and by the regenerated bindings.
4. The readiness state reaches `ready`. The debug hook can force `failed` and a delay, and the watchdog dialog appears after 20 s when the frontend report is missing. Show it with a shortened debug timeout in a test or a screenshot.
5. The canvas color test passes, and changing the token value makes it fail.
6. A corrupt settings file and a missing one both start with defaults. Unit tests cover both.
7. `cargo test --workspace`, `cargo clippy --workspace --all-targets -- -D warnings` and `cargo fmt --all --check` pass. The WP-0.4d guards are green. The frontend `npm test` still passes with the regenerated bindings. The style gate is clean on `desktop`.

## Required tests

- Rust unit tests for the settings, readiness, startup marks, canvas color and round trips.
- Reliability: none.

## Commands to run

- `cd desktop && cargo test --workspace && cargo clippy --workspace --all-targets -- -D warnings && cargo fmt --all --check`
- `cd desktop && cargo run -p wdt-ipc-contract --bin export-ipc-contract`
- `cd desktop/frontend && npm run lint && npm test`
- `cd desktop && cargo tauri build --debug`
- `PYTHONPATH=/tmp/claude-1001/s/486527174779/scratchpad/pydeps python3 tools/style-gate/style_gate.py check --changed --scope=desktop`

## Notes from the orchestrator

- The research probe app lives in the scratchpad, from DESKTOP_STARTUP.md. Read its findings, and write your own code.
- The display is X11 on this host. If you need a nested server for screenshots, the researcher used `Xephyr` with `kwin_x11`.
- Names: full words. Builders for 3 or more fields. Observer style for readiness. No comments. Clippy and the WP-0.4d IPC rules apply: `Option` only as a field, no rename attributes, no floats.
- Report sections: CHANGED PATHS, COMMANDS RUN with results, NEW DEPENDENCIES, PERMISSIONS (each with its reason), IPC NAMES (confirmed or renamed), SHARED FILE CHANGES PROPOSED, OPEN QUESTIONS.

---

## Outcome (filled by the orchestrator after the commit)

- Commit SHA:
- CI run:
- Review rounds:
- Follow-ups created:
