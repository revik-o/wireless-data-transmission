# Reviews: WP-0.6d, Design and performance docs catch-up; DS1 ends at windowShown on Linux

## wdt-code-reviewer (sonnet), round 1, 2026-12-22

VERDICT: REQUEST_CHANGES.
Blocking (fixed in round 2, confirmed by the orchestrator: 81 tests OK, grep finds none of the removed names):
- The trace `platform` field was speculative (Rust never writes it; D-57 does not define it) and an unknown value raised after the app had run. Removed; the lab uses the platform it runs on.
Non-blocking (fixed): `platform` and `end_marks` are required fields; `window_shown_without_reason` is a boolean; the platform is resolved once in the runner constructor, so an unsupported platform fails before any app is spawned (tested).
Verified: the four documents equal the architect's FU-57 patch (`git apply --reverse --check`); the PERFORMANCE.md DS1 row matches the code (Linux `windowShown`, Windows `windowCreated`, budgets 200 and 600 ms unchanged); Linux without `windowShown` fails with no fallback.
Accepted: the brief named `docs/testing/PERFORMANCE.md` by mistake; the real file is `docs/architecture/PERFORMANCE.md`.
