# WP-1.3e: CI fix: Windows clippy in wdt-session; flaky startup_marks test (FU-82)

- Owner agent: wdt-rust-engineer
- Lane: B (desktop)
- Path scope: `desktop/crates/wdt-session/`, `desktop/src-tauri/src/startup_marks.rs` (and its test module, if separate)
- Tags: none
- Depends on: WP-1.3c (be4ec85)

## Scope

1. CI run 51202487396 (Desktop Windows) fails clippy: `crates/wdt-session/src/windows_process_hardening.rs:4` `pub fn apply() -> std::io::Result<()>` is `clippy::unnecessary_wraps` on Windows. Fix without any `allow` attribute and without disabling the lint: keep one platform-neutral `ProcessHardening::apply()` signature that compiles clean on Linux and Windows (for example, the Windows variant does real work that can fail, or the shared signature changes so that neither platform wraps needlessly). The WER exclusion (`WerAddExcludedApplication`) is still pending a researcher check, so do not add it here. Check Windows locally with `cargo clippy --workspace --all-targets --target x86_64-pc-windows-msvc -- -D warnings` if the target is installed, or `cargo check` with `--target x86_64-pc-windows-gnu`; report what you could run.
2. FU-82: `desktop/src-tauri/src/startup_marks.rs:386` `a_repeated_policy_violation_stops_growing_the_memory_and_the_log_after_the_maximum` failed once, then passed on rerun. Find the race or timing dependency and remove it (no retries, no longer sleeps as the fix). Show the cause in the report. Run the test at least 200 times in a loop.

## Acceptance

`cd desktop && cargo test --workspace && cargo clippy --workspace --all-targets -- -D warnings && cargo fmt --all --check`; style gate clean on the scope. Report in under 10 lines: CHANGED PATHS, cause of the flake, commands.
