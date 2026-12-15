# WP-0.5a reviews

## Engineer report, round 0 (summary, 2026-12-15)

**Change.** Four workflows (`android`, `desktop-linux`, `desktop-windows`, `style-gate`) on `ubuntu-24.04` and `windows-latest`, with `permissions: contents: read`, concurrency, no secrets and `persist-credentials: false`. Also:
- `.github/scripts/verify_startup_trace.py`, with 10 tests, for the Windows real-app start (D-62 point 4 note);
- Windows-only symlink tests that print `SKIPPED:`, which becomes a warning annotation when the runner lacks the privilege;
- `.gitattributes` (LF, `*.bat -text`, binaries) and `.idea/` in `.gitignore`.

**Out-of-brief additions.** The orchestrator accepted the script and the `lib.rs` helper declarations.

**Actions pinned by SHA.** checkout v7.0.1, setup-java v6.3.0, gradle/actions v6.5.0 (`cache-provider: basic`), setup-node v7.2.0, setup-python v7.1.0, cache v6.1.0, Swatinem/rust-cache v2.9.3, upload-artifact v7.0.2. Android cmdline-tools 24.0, with sha1 verified.

**Local checks.**
- actionlint 1.7.12 is clean.
- Android CI simulation: clean Gradle home and fresh SDK, all three command sets pass.
- Rust fmt, clippy and test pass; Windows-target clippy compiles the Windows code.
- Frontend lint, 162 unit tests and 24 e2e tests pass.
- The style gate passes in both modes.

**Path filters (simulated).** Docs-only pushes start nothing. Protocol vectors start Android plus both desktop workflows.

**Estimate.** The slowest job is about 20 minutes with warm caches.

**Open questions.**
- Windows symlink privilege and WebView2 on the runner are unproven until the first run.
- The reasoning for `cache-provider: basic` and the Android CLI install needs a place in `docs/`.

## wdt-code-reviewer, round 1

Verdict: REQUEST_CHANGES

Blocking:
1. `desktop-windows.yml:71-72`: the skip is never detected. `eprintln!` goes to stderr, but only stdout is piped. libtest prints `test name ... ` first, so `^SKIPPED:` never matches; the reviewer proved this with a scratch crate. Pipe `2>&1`, drop the anchor, and prove the warning branch fires.
2. `desktop-windows.yml:72-77`: if the `symbolic_link` filter matches nothing, the summary still claims the links were refused. Require `3 passed`, or the three tests as `ok`.
3. `desktop-linux.yml:100-108`: on a cache miss the Playwright browser is never installed. Add `npx playwright install chromium` when the cache misses.

Non-blocking:
- Android CLI: in cmdline-tools 24.0, `sdkmanager` hands off to the Android CLI, and `~/.androidrc` plus `--no-metrics` is the strongest documented opt-out. Owner question Q-42. Add a step that fails unless `analytics.settings` has `"hasOptedIn":false`. The CLI that `android` downloads at runtime has no checksum (for 0.5b).
- `android.yml:68-72`: setup-gradle runs after `gradle.properties` is written; watch the first run.
- Add `.gitattributes` to the Windows path filter.
- `verify_startup_trace.py:112` removes every `--`, not only the first.
- `.gitattributes`: add `spikes/**/results/** -text`.

Confirmed: permissions, credentials, no secrets, env-only event data, SHA pins, concurrency, line-ending rules, commands, path filters and the style gate fallbacks. 10 script tests and 148 Rust tests pass; actionlint is clean.

## Engineer report, fix round 1 (summary)

- Windows skip detection: `2>&1 | tee` with `pipefail` and an unanchored match; the step fails unless `test result: ok. 3 passed; 0 failed`. Both branches were simulated with a stub cargo.
- The Playwright browser is installed when its cache misses.
- The Android opt-out check is added.
- `.gitattributes` is in the Windows path filters.
- Only the leading `--` is removed (2 new tests).
- `spikes/**/results/** -text` is added.

actionlint is clean, 12 script tests pass, and the style gate `--all` is clean.

## wdt-code-reviewer, round 2 (confirmation)

Verdict: APPROVE

All three blocking findings are fixed, with no new defects. A panicking test still fails the step. Record in the outcome which Windows branch (skipped or ran) the first real run takes.
