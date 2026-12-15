# WP-0.4e: Desktop startup measurement (D-58)

- Owner agent: wdt-test-engineer
- Lane: E, exclusive (nothing runs in lanes A or B at the same time)
- Path scope:
  - `tools/performance-lab/` (new)
  - `docs/testing/performance/` (new)
  - Only if a fault injection below needs it: a debug-only hook in `desktop/src-tauri/src/debug_startup_hooks.rs` and its call site, compiled only with `debug_assertions` like the existing `WDT_DEBUG_NODE_START` hook. Report any such change separately.
- Tags: test, performance
- Depends on: WP-0.4c (69d4957), WP-0.4f (a969a48)

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit.

## Goal

A repeatable command that measures desktop cold and warm start against the PERFORMANCE.md budgets, and the first committed baseline for the skeleton.

## Scope

1. `tools/performance-lab/` with its first command, `desktop-startup`. Python 3 standard library only, unless a dependency is unavoidable; if one is, report it.
   - It starts a given desktop build N times with `WDT_STARTUP_TRACE`, reads the D-57 startup marks from the trace, and reports the median and 90th percentile of DS1 to DS4 as JSON and Markdown.
   - The report includes the host's CPU, memory, OS, display server and WebView version.
   - Times are measured from a `CLOCK_MONOTONIC` reading taken just before the process is spawned. DS2 places first contentful paint on the monotonic clock as D-57 point 11 describes.
   - A run whose trace has any `contentSecurityPolicyViolation` entry fails.
   - Optional `--record`: on Linux, a 60 frames per second FFmpeg `x11grab` recording, with the app under `GDK_BACKEND=x11`. FFmpeg is an external tool, run as a separate process and never linked or bundled (D-44). It checks DS2 against the first non-canvas frame, and DS5 (zero light frames from the window's first frame until DS4 plus the fade).
2. Its own tests: unit tests for trace parsing, percentiles and the light-frame check, with fixture traces and fixture frames, not live runs.
3. The first baseline: 20 warm runs of the skeleton on this host, written to `docs/testing/performance/desktop-startup-baseline.md` and `.json`. Use the build from `cd desktop && cargo tauri build --no-bundle`, which is release; say which build you used. Write a proposal, not an edit, for whether the DS budgets in PERFORMANCE.md should change. The architect decides.

## Out of scope

- Windows measurement (`gdigrab`; DS5 on Windows is checked on RD-W at H2).
- CI wiring. WP-0.5 decides whether CI runs it.
- Android startup (WP-2.12).

## Inputs to read

- `docs/architecture/PERFORMANCE.md` sections 3 and 4 only (the DS table and the Linux recording notes).
- `docs/architecture/DECISIONS.md` D-57 point 11 and D-58 only.
- `docs/research/PROFILING_AND_CLOCKS.md`, the Linux clock and FFmpeg parts only.
- Prior art from WP-0.4f, not committed and only for reference: `/tmp/claude-1001/s/749664851855/scratchpad/startup/measure_starts.py` and `analyse_frames.py`. They may have been cleared. Write your own clean version; do not copy names that break the style rules.
- `CLAUDE.md` code rules: no comments, full names.

## Acceptance criteria

1. 20 warm runs produce the JSON and Markdown report.
2. A 300 ms delay injected before window creation (debug hook) makes the DS1 check fail.
3. A white window background injected in a test build makes the DS5 check fail with `--record`.
4. A `style` attribute placed in a component template of a test build makes the run fail through the CSP violation rule. Revert the test build change afterwards; it must not remain in the diff.
5. The unit tests pass, and the style gate is clean on `tools/performance-lab` and any changed Rust file.

## Commands to run

- The tool's own unit tests (you choose the runner; document the command in `tools/performance-lab/README.md`).
- `python3 tools/performance-lab/performance_lab.py desktop-startup --runs 20` (or the name you choose).
- If Rust changed: `cd desktop && cargo test --workspace && cargo clippy --workspace --all-targets -- -D warnings && cargo fmt --all --check`.
- Style gate: `PYTHONPATH=<scratchpad>/pydeps python3 tools/style-gate/style_gate.py check --changed --scope=tools/performance-lab` (see LESSONS_LEARNED.md).

## Notes from the orchestrator

- Token budget rules (`docs/plan/STATUS.md`): run the 20-run baseline once. The fault-injection checks may use 3 runs each. Report in under 80 lines: CHANGED PATHS (matching `git status --porcelain`, no `??` in scope; use `git add -N` for new files), COMMANDS RUN with results, NUMBERS, the BUDGET PROPOSAL, and the CLAUDE.md command line to add.
- Stop every process you start (Xephyr, window manager, FFmpeg, the app) by its process id.

## Outcome (filled by the orchestrator after the commit)
