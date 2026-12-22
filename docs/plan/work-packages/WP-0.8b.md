# WP-0.8b: Phase 0 cleanup, composite CI actions and a license and permission consistency test

- Owner agent: wdt-devops-engineer
- Lane: E exclusive
- Path scope: `.github/actions/`, `.github/workflows/`, `.github/scripts/`, `tools/package-check/` (tests and a consistency check only; `release-policy.json` content unchanged), `tools/license-policy/` or wherever the license allowlists live (consistency check only), `desktop/frontend/scripts/` (only if a license allowlist is read there)
- Tags: security (the license and permission lists feed the release policy; the security reviewer checks that no list widens)
- Depends on: WP-0.8a
- Size estimate: M (capped at 1,500 changed lines)

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the review.

## Goal

This WP fixes two findings of the Phase 0 whole-phase review (`docs/plan/reviews/PHASE-0-EXIT.md`, step 2).

## Scope

1. CI steps are copied across workflows: the Rust toolchain setup, the Tauri CLI install, and the JDK and Gradle setup.
   - Make one composite action each under `.github/actions/`, next to the existing `android-sdk-setup`, and use them everywhere.
   - Keep every pinned version, sha and cache key exactly as it is now. Versions come from one place.
   - The supply-chain Gradle job skips the SDK action. Make it use `android-sdk-setup` if it needs the SDK, or record why not.
2. The license allowlist exists in three formats: cargo-deny `deny.toml`, the npm license check and the Gradle license report allowlist. The Tauri permission list exists in three places: the capability file, `release-policy.json`, and `build.rs` or the generated permissions.
   - There is no consistency test today. Add one test (Python, stdlib, in `.github/scripts/tests` or `tools/package-check/tests`) that reads all three of each and fails when they differ.
   - Lists may differ in identifier spelling (SPDX in all three). Where an ecosystem needs an extra entry, the test holds a named, explained exception table in data, not in comments.
   - Do not change any allowlist content. If the lists differ today, report the differences and make the test pass only through the exception table, with each entry justified in the report.
3. Run the consistency test in CI, in Supply chain or python-tools, with path filters on all six sources.

## Acceptance criteria

1. Every workflow still parses, and actionlint is clean.
2. The step logic in the workflows that use the new actions is equivalent. Show a before/after list of versions and cache keys.
3. The consistency test passes. Show that it fails when one entry is removed from any one list: a temporary local edit, reverted.
4. The `tools/package-check` and `.github/scripts` unit tests pass.
5. The style gate is clean.

## Notes from the orchestrator

- You cannot run the workflows locally. CI on the push proves them. Keep the change mechanical.
- Report under 20 lines: CHANGED PATHS, the version and cache-key table, any list differences found, and commands with results.
