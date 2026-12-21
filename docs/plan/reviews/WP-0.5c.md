# Reviews: WP-0.5c, CI extended checks, desktop: bundles, package dependency check, CSP smoke

## wdt-code-reviewer (sonnet), round 1, 2026-12-21

VERDICT: REQUEST_CHANGES.
Blocking (fixed in round 2, confirmed by the orchestrator with grep and 39 passing tests):
- `tools/package-check/tests/test_package_check.py`: no test read `Recommends`. Now Depends, Pre-Depends, Recommends (deb) and requires, recommends (rpm) are tested.
- `served_policy_check.py:50-60`: only `style-src` and only lowercase `'unsafe-inline'`. Now case-insensitive and also `style-src-elem`, `style-src-attr`.
Non-blocking (all fixed in round 2): `save-if` could never be true; schedule and dispatch work only from the default branch (added a push trigger path-filtered to the workflow's own inputs); `dangerousDisableAssetCspModification` not rejected; duplicate directives must use the first occurrence; `rel` case; the script renamed `derived_policy_check.py` (it derives the policy, it does not read the served header); unit and static checks moved before the long build; `choco install nsis` pinned to 3.13.0 (NSIS is not on the Windows Server 2025 image).
Noted: D-48 asks for an NSIS installer in en, ru and uk; `tauri.conf.json` has no NSIS languages yet (WP-8.4). Verified: the derivation matches Tauri 2.13.1 `replace_csp_nonce` and tauri-utils html nonce injection.

## wdt-security-reviewer (sonnet), 2026-12-21

VERDICT: APPROVE. Blocking: none.
Non-blocking (FU-58 unless noted):
- `derived_policy_check.py:56-71`: only style-src is judged; a weaker served `script-src`, `default-src`, `connect-src`, `img-src` or a missing `object-src 'none'` would pass, and the trace step only detects a policy that is too strict.
- Script nonces in the index are harmless; script-src safety rests on Tauri's hashing.
- No gate on capabilities: fail on a `remote` key, a `*` window, `dangerousRemoteDomainIpcAccess`.
- `package_check.py:6`: add a `readelf -d` NEEDED check for appindicator and dbusmenu (hardening; tray crates dlopen).
- The cargo-tauri binary cache is keyed on the version only; lockfile-hashed key or checksummed install later.
- Release binaries embed build paths; WP-8.4 adds `--remap-path-prefix` or trim-paths. Name artifacts `*-unsigned`.
- `choco` trusts the community package checksum; its output is never uploaded.
Sound: `pull_request` not `_target`, contents read, persist-credentials false, no secrets, SHA pins, no untrusted input in `run:`, no cache cross-poisoning between PR, branch and main scopes, `reg import` fixed content on an ephemeral VM, dbus-run-session and Xvfb isolation, globs fail closed.
Threat model notes (FU-57 architect): `WDT_STARTUP_TRACE` is a diagnostic honored in release builds, the trace writer must stay bounded; once the app opens listeners, the CI start step binds loopback only or runs in a network namespace; SUPPLY_CHAIN.md row for FU-56.
