# Reviews: WP-0.8a, shared Python tool helpers and performance-lab tests in CI

## wdt-code-reviewer (sonnet), 2026-12-22

VERDICT: APPROVE. No blocking findings.

Verified:
- Behavior is preserved for stop_process, wait_until and platform detection.
  - The one change is an improvement: performance-lab now ends the whole process tree on Windows with `taskkill /T /F`.
  - POSIX behavior is unchanged.
- Each sys.path insertion uses `Path(__file__).resolve()`. Every documented command works from any cwd, and so does the CI call of `verify_startup_trace.py`.
- No module names collide with other modules.
- Unit tests pass:

  | Suite | Result |
  |---|---|
  | python-support | 10 OK |
  | performance-lab | 82 OK |
  | transfer-lab | 74 OK |
  | style-gate | 15 OK |
  | .github/scripts | OK |

- Workflow filters cover `tools/python-support/**`, and desktop-extended's push filter now matches its pull_request filter.
- The style gate is clean, and no old duplicate remains.

Non-blocking items, fixed by the engineer and confirmed by the orchestrator with grep and tests:
- `current_platform()` now calls `is_windows()`.
- `condition` is typed `Callable[[], bool]`.
- `accepts_connections` is now private.

## Engineer checks

- `transfer_lab.py selftest` passed.
- `run --suite ci` passed: the smoke scenario, seed 1, met I1, I3, I4, I5 and I6.
- actionlint 1.7.12 is clean.
