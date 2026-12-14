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

Verdict: REQUEST_CHANGES

Blocking:
1. `frontend_startup_report_commands.rs:47`: the frontend's `errorMessage` is logged as the tracing `message` field, which tracing-subscriber writes raw, so a newline forges log lines (reproduced); the same string reaches the GTK dialog, where a NUL panics `CString::new(...).unwrap()` in rfd. Rename the field, bound every free-text report field (for example 1 KiB) and replace control characters including NUL at receipt (`errorMessage`, `violatedDirective`, `blockedResource`); tests for newline, NUL, oversize.
2. `startup_marks.rs:15,111`: unbounded trace buffer and file grow per report call; a repeated policy violation grows memory and the log for the process lifetime. Cap (for example 256), count drops, log once, test.
3. `lib.rs`, `Cargo.toml`, `tauri.conf.json:5,16`: a plain `cargo build --release` leaves `custom-protocol` off, so Tauri runs in dev mode: loads `http://localhost:4200`, applies `devCsp`, and treats that origin as local with every command. Fail the build for dev mode without `debug_assertions` (`compile_error!` or a `build.rs` check).

Non-blocking:
- No `on_navigation` or `on_new_window` restriction (`main_window_factory.rs:22`): allow the app origin only, deny new windows (before WP-3.x renders peer content).
- Consider `freezePrototype: true`.
- Capability tests miss non-core plugin grants (`ipc_command_names.rs:42-90`): assert the complete permission set, a single capability file, and no `remote` key.
- Settings read has no size limit or file-type check (`settings_file.rs:21`); write lacks `sync_all` and follows a temp-file symlink (`:47`).
- `WDT_STARTUP_TRACE` truncates any path and follows symlinks (`startup_marks.rs:31`); refuse non-regular files.
- Warning about the trace file is lost before logging is installed (`application_runner.rs:16-21`).
- `RUST_LOG` honoured in release: record a never-log-secrets rule.
- `transferIdentifier` unbounded in the stand-in; the real command must validate.
- Single-instance D-Bus method accepts any arguments from the session; treat paths as untrusted in WP-3.x.
- `unsafe` in the clock crate is sound; WP-0.5 adds a Windows `cargo check`.
- Fine: dialog and fs plugins not exposed, debug hooks compiled out of effect in release, release CSP, trace JSON escaping, licences (MPL-2.0 unmodified only, no GPL).

Threat model notes for the architect: a free-text IPC field rule (length, control characters, never the `message` field); shipped binaries only from `cargo tauri build`; WebView navigation restricted to the app origin; the single-instance D-Bus name is a same-session entry point.
