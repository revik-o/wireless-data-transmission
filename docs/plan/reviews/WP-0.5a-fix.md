# WP-0.5a-fix reviews

## Engineer report (summary, 2026-12-15)

- Added one `pub(crate) const PROTOCOL_ORIGIN_URL` in `application_origin.rs`: `http://tauri.localhost/` on Windows, `tauri://localhost/` elsewhere.
- `navigation_policy::protocol_origin()` and the `application_state` test helper both use it.
- The orchestrator confirmed the cause in the log of run 49600767877: six tests failed with "<command> not allowed. Plugin not found".
- Checks: Rust test, clippy and fmt pass; Windows-target clippy is clean; the style gate passes.

## wdt-code-reviewer, round 1

Verdict: APPROVE

- Production strings are byte-identical, and production behaviour does not change on either OS.
- D-62 point 4 still holds.
- No other test hard-codes the accepted origin.
- 148 tests pass, and the style gate is clean.

Non-blocking: the D-62 point 4 status note still says the string lives in `navigation_policy.rs`; it now lives in `application_origin.rs`. This goes to the architect (FU-36).
