# Reviews for WP-0.4c

## Engineer report, round 0 (summary)

- `desktop/src-tauri/` (crate `wdt-desktop`, 49 source files), nested crate `desktop/src-tauri/monotonic-clock` (`wdt-monotonic-clock`), new contract types in `wdt-ipc-contract`, `wdt-window-chrome` skeleton, regenerated `ipc-contract.ts`, `desktop/README.md`.
- Checks: fmt, clippy clean; `cargo test --workspace` 192 passed (89 in `wdt-desktop`); bindings equal a fresh export; frontend lint and 90 tests pass; `cargo tauri build --debug` builds; style gate clean (86 files).
- Startup marks, 5 warm debug starts under Xephyr: DS1 (`processEntered` to `windowCreated`) median 114.0 ms; `pageLoadStarted` 246.4 ms after process entry; `nodeReady` 1.2 ms after the window.
- Watchdog dialog shown with a 3 s debug timeout; canvas color mutation test fails as expected; corrupt and missing settings fall back to defaults.
- Permissions: start-dragging, internal-toggle-maximize, toggle-maximize, minimize, close, event listen and unlisten, seven generated command permissions; no `*:default`. Release CSP without `unsafe-inline`; dev CSP allows inline styles and the dev server socket.
- Not verified: Windows clock code never compiled; release CSP not run against a real Angular build (WP-0.4f).
- Open questions: `unsafe` for `QueryPerformanceCounter` under the workspace `forbid` (default: nested crate with its own lint table); bundle identifier `com.revik.wdt`; placeholder icon; geometry saving on close added; `libdbus-1-dev` missing from prerequisites.

## wdt-code-reviewer, round 1

Pending.

## wdt-security-reviewer, round 1

Pending.
