# Reviews: WP-0.8e, Phase 0 dependency refresh

## wdt-code-reviewer (sonnet), round 1, 2026-12-22

VERDICT: REQUEST_CHANGES (no code defect, one missing proof).

Blocking: Gradle 9.9.4 is outside KGP 2.5.0's documented range (9.8.1). D-38 kind 2 allows adopting it only after the API 19 and API 37 emulator suites pass on it.
Fix (round 2, confirmed by the orchestrator with grep): `android-emulator.yml` now runs on push when `android/gradle/**` changes. The push of this WP runs both suites on 9.9.4. The Gradle row records the adoption as conditional, and a red run reverts the WP to 9.8.1 with the Compatibility pin.

Verified:
- androidx.core 1.20.0 serves only ui-modern. The legacy catalog (`legacyLibs.versions.toml`) is untouched.
- The wrapper sha256 matches services.gradle.org, and `./gradlew --offline help` works.
- The Angular lock has no new packages, every source is registry.npmjs.org with sha512, and the license and lock-source checks pass.
- Baseline rows match.

Non-blocking:
- The Cargo.lock edge moves are recorded in the baseline.
- Nothing ties the `tauri` crate minor to `@tauri-apps/api` except Cargo.lock and the CI CLI version (FU-67).
- npm 12.2.3 is not enforced in CI (FU-67).
- cargo deny is confirmed by CI Supply chain.

## Gradle 9.9.4 emulator proof

Recorded by the orchestrator after the push, in STATUS.md and the Gradle row.
