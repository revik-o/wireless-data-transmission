# WP-0.8e: Phase 0 dependency refresh

- Owner agent: wdt-devops-engineer
- Lane: E exclusive
- Path scope: `android/gradle/libs.versions.toml`, `android/gradle/wrapper/`, `android/build-logic/` (version settings only), `desktop/Cargo.toml`, `desktop/Cargo.lock`, `desktop/frontend/package.json`, `desktop/frontend/package-lock.json`, `tools/*/package.json` and their locks, `.github/workflows/` (Node and tool versions), `docs/research/VERSION_BASELINE.md` (rows for what you change)
- Tags: none
- Depends on: Phase 0 exit, WP-0.8c, WP-0.8g, committed
- Size estimate: S (version bumps), plus whatever a bump forces

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the review.

## Goal

Every dependency is at its latest stable version (CLAUDE.md rule 7). The research scan is in VERSION_BASELINE.md, section "Refresh checked 2026-12-22" (commit 162018a).

## Scope

1. Apply the updates found by the scan.
   - Android: androidx.core 1.20.0 (modern flavor only; legacy pins stay), activity and activity-compose 1.13.1, fragment 1.9.2 if declared, animal-sniffer engine 1.30.0.
   - Rust: tokio 1.55.0, bon 3.11.0, rustix 1.1.7 (lock).
   - npm: the @angular packages 22.3.4, @angular/cli and @angular/build 22.3.2, @playwright/test 1.66.1, prettier 3.10.3, typescript-eslint 8.77.0.
   - CI: Node 26.15.1.
2. npm 12 (the `packageManager` field, currently 11.21.3). CLAUDE.md rule 7 says latest stable, and a major version is no pin reason by itself. Upgrade, then run `npm ci --ignore-scripts` and all frontend and tools checks.
   - If npm 12 breaks something you cannot fix within this WP, keep 11.21.3 and add a pin row with the reason and the exit condition (D-38).
3. Gradle: try 9.9.4. The current pin, 9.8.1, says "try at a refresh".
   - If the build, the TestKit tests, the configuration cache and the license report all pass, update the wrapper (with checksum) and close the pin.
   - If not, keep 9.8.1 and record what failed in the pin row.
4. G5 from the drift check: add Pins rows for the exact versions of `tauri`, `tauri-build` and `style-dictionary` (D-38: reason and exit condition), or switch them to normal requirements if exactness is not needed. Check why they are exact first.
5. Do not change ZXing (not declared; 3.6.0 breaks API 19). Leave all legacy pins alone.

## Acceptance criteria

1. Android: `./gradlew assembleLegacyDebug assembleModernDebug test lint detektMain detektTest ktlintCheck animalsnifferMain checkLicenses` passes.
2. Rust: `cargo test --workspace`, clippy, fmt and `cargo deny --locked check` pass, if cargo-deny is installed; otherwise say so and CI confirms it.
3. Frontend: `npm ci --ignore-scripts`, lint, test, e2e and the supply-chain scripts from CLAUDE.md pass.
4. Tools: `tools/design-tokens` `npm ci --ignore-scripts && npm test`.
5. VERSION_BASELINE.md rows match what is declared.
6. actionlint is clean.

## Notes from the orchestrator

- Report under 25 lines: what was updated, what was kept and why (pin rows), commands with results, CHANGED PATHS.
