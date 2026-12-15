# WP-0.4e reviews

## Engineer report, round 0 (summary, 2026-12-15)

**Change.** New `tools/performance-lab/` (standard library only; `desktop-startup` command, 56 unit tests with fixtures) and `docs/testing/performance/` (baseline, recording baseline, budget proposal). There is a debug-only `WDT_DEBUG_WINDOW_DELAY_MILLISECONDS` hook in `debug_startup_hooks.rs` and `startup_sequence.rs`, and `DebugStartupHooks` moved to a bon builder.

**Baseline.** 20 release runs (`cargo tauri build --no-bundle`) under Xephyr with KWin and software rendering, on a Ryzen 7 7735U with WebKitGTK 2.54.3:

| Id | Median | 90th percentile | Largest of 20 | Budget |
|---|---|---|---|---|
| DS1 | 114 ms | 118 ms | 120 ms | 200 ms |
| DS2 | 211 ms | 217 ms | 237 ms | 400 ms |
| DS3 | 242 ms | 250 ms | 263 ms | 700 ms |
| DS4 | 433 ms | 444 ms | 456 ms | 1,000 ms |

DS5: 0 light frames in 5 recorded runs.

**Fault checks** (3 runs each, debug builds):
- a 300 ms window delay fails DS1 (median 450 ms);
- a white canvas fails DS5;
- an inline `style` attribute fails through the CSP rule.

Both test-build changes were reverted.

**Proposal.** Keep all budgets, re-measure after WP-3.3, and lower the DS2 recording tolerance to 50 ms (a harness option). No cold runs were possible, because dropping the page cache needs root (Q-22).

**Lane note.** The owner's lane file has no entry for `wdt-test-engineer`; writes were not blocked.

## wdt-code-reviewer, round 1

Verdict: REQUEST_CHANGES

Blocking:
1. `frame_recorder.py:36-58, 148-152`: the `rawvideo` output with `-copyts` runs at a constant frame rate. When x11grab falls behind, FFmpeg duplicates frames after `showinfo`, so stdout has more frames than `pts:` lines, and `zip()` pairs pixels with the wrong timestamps. That moves the first window frame, the DS2 cross-check and the DS5 cutoff. Reproduced with FFmpeg 7.1.6: `dup=10` gave 60 frames for 50 timestamps; `-fps_mode passthrough` gave 50 for 50. Fix: add `-fps_mode passthrough`; `stop()` raises `RecordingError` on a count mismatch (allowing one trailing partial frame); unit tests for both.
2. `startup_runner.py:86-101`: an app `Popen` failure leaves FFmpeg running, and an exception or `KeyboardInterrupt` in `_finish_recording` leaves the app orphaned with the single-instance lock. Fix: guard the app `Popen` and stop the recorder on failure; run `_stop_process` in its own `finally`; add a unit test with a raising fake recorder and a stub binary.

Non-blocking:
- DS2 placement and the nearest-rank P90 are correct, and so is the gray 188 threshold.
- False-alarm risk on a live desktop display: refuse the session's own display, or warn about a large change rectangle.
- The Rust hook compiles out of release builds.
- `NANOSECONDS_PER_MILLISECOND` is defined three times, plus a bare `1_000_000`.
- Split `render_markdown`; `build_report` and `_run_in` are large.
- `startup_runner.py:12` has an unused import.
- Recording memory can reach about 480 MB; consider a cap.
- The WebView version comes from pkg-config; label it so.

Checks: 56 Python tests pass, the style gate is clean, and `cargo test -p wdt-desktop` passes 148.

## Engineer report, fix round 1 (summary)

- `-fps_mode passthrough` added, and `pair_frames_with_timestamps` raises on a count mismatch (6 tests).
- `_run_in` cleanup is nested, so the app and the recorder are always stopped (5 tests with a stub app).
- `--display` is required, and the session's own display is refused (4 tests).
- One `NANOSECONDS_PER_MILLISECOND`; the unused import is removed; `render_markdown` is split; the WebView label is clarified.

71 tests pass and the style gate is clean. The 5 recorded runs were redone: DS5 0 light frames; the first non-canvas frame comes 4 to 17 ms after DS2.

## wdt-code-reviewer, round 2 (confirmation)

Verdict: APPROVE

Both blocking findings are fixed; a second `stop()` during cleanup is safe.

Non-blocking (FU-34):
- `_release_recorder` uses `except Exception: pass`. Narrow it to `RecordingError` and `OSError`, or record the failure.
- `spawn_nanoseconds` is read before `_spawn`, which runs `mkdir` and copies the environment. Read the clock right before `Popen` (D-57 point 11).
- `frame_recorder.start()`: a `KeyboardInterrupt` while waiting for the first frame skips `stop()`.
