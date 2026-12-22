# WP-0.5e: CI hardening: package policy checks (FU-58) and a shared Android SDK setup action (FU-59)

- Owner agent: wdt-devops-engineer
- Lane: E exclusive
- Path scope: `tools/package-check/`, `.github/workflows/`, `.github/actions/`
- Tags: security
- Depends on: WP-0.5c, WP-0.5d, WP-0.FU60, committed
- Size estimate: M

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the reviews.

## Goal

Two follow-ups from the WP-0.5c and WP-0.5d reviews:

- `tools/package-check` judges the whole content security policy and the Tauri capabilities of the built desktop packages, not only `style-src`.
- One composite action sets up the Android SDK for both Android workflows.

## Scope

1. FU-58, `tools/package-check` (`derived_policy_check.py` and its tests):
   - CSP: judge `default-src`, `script-src`, `connect-src` and `img-src`. Each must have no `*`, no `'unsafe-inline'`, no `'unsafe-eval'` and no bare scheme (`https:`, `http:`, `ws:`). `data:` is allowed only in `img-src`. `object-src 'none'` is required. Directive and keyword matching is case-insensitive, as `style-src` is today.
   - Capability gate on `desktop/src-tauri/capabilities/*.json` and the generated capability schema in the package: no `remote` URLs, no `*` window, no `dangerousRemoteDomainIpcAccess`.
   - Linux package: a `readelf -d` NEEDED check that the binary does not link appindicator or dbusmenu (D-72 and the tray decision: check `docs/architecture/DECISIONS.md` for the current tray rule and assert that rule, not an assumption; report what you found).
   - Artifacts uploaded by `desktop-extended.yml` are named `*-unsigned`.
   - Use a cargo-tauri cache key, or a checksummed install, for the tauri-cli install in `desktop-extended.yml`.
   - Tests: one passing and one failing fixture per rule.
2. FU-59: a composite action `.github/actions/android-sdk-setup/action.yml` for the Android SDK setup that `android.yml` and `android-emulator.yml` share: cmdline-tools pin, licenses and the packages input. Both workflows use it.
   - Keep the SHA pins, `permissions: contents: read` and the existing path filters. Add the action folder to both workflows' path filters.
   - Decide whether the emulator workflow's pull request trigger keeps its path filter once required checks are set before P1. Write the recommendation in the report; do not change branch protection.
   - Changing `android-emulator.yml` triggers the emulator workflow on push. That run also confirms WP-0.FU60 in CI, and the orchestrator watches it.

## Acceptance criteria

1. `cd tools/package-check && python3 -B -m unittest discover -s tests -t .` passes, with the new rule tests.
2. The current committed CSP and capabilities pass the new checks. If they do not, stop and report the finding instead of loosening a rule.
3. `actionlint` passes on all workflows and the action.
4. The style gate is clean on `tools/package-check`.
5. The orchestrator verifies the workflows after the push: Android, Android emulator (both API levels), Desktop extended (run it only if its path filter triggers it).

## Notes from the orchestrator

- No secrets, no new third-party actions without a SHA pin, and `--proto '=https'` on curl.
- Report under 30 lines: CHANGED PATHS, commands with results, findings against the committed CSP and capabilities, and the trigger recommendation.
