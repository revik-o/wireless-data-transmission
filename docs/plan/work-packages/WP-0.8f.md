# WP-0.8f: Android release builds with R8, unsigned release APKs in CI, legacy single-dex check

- Owner agent: wdt-devops-engineer
- Lane: E exclusive
- Path scope: `android/app/` (build script, `proguard-rules.pro` or the equivalent keep file, tests), `android/build-logic/` (if a convention plugin is the right home), `.github/workflows/android.yml` and other Android workflows, `.github/scripts/` (a dex check script and its tests), `docs/testing/` only for a changed command
- Tags: security (release build configuration; no signing material)
- Depends on: WP-0.8b
- Size estimate: S to M

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the review.

## Goal

Close the D-55 and D-42 drift from the Phase 0 drift check (FU-64): `app` has no release build type configuration, so R8 is off; CI builds debug only and has no dex report or single-dex check for the legacy release APK.

## Scope

1. A release build type for both flavors, with `isMinifyEnabled = true` and `isShrinkResources = true` (R8, AGP defaults; `proguard-android-optimize.txt` plus a project keep file).
   - Keep rules only for what reflection or the manifest needs. Explain each rule in the report, never in comments.
   - Releases stay unsigned in this WP: no keystore, no signing config, no secrets. Signing is a later WP owned by the owner (D-24, CLAUDE.md "Never").
2. CI builds `assembleLegacyRelease assembleModernRelease`. It uploads both unsigned APKs as artifacts named `*-unsigned`, matching the desktop naming of WP-0.5e.
3. A dex report and a check, per D-55: for each legacy APK (release and debug) CI prints the dex file count and the method reference count per dex file. It fails when the legacy release APK has more than one dex file.
   - Use `apkanalyzer` from the SDK command-line tools, or read the dex headers directly with a small stdlib Python script. A script gives deterministic tests.
   - Add unit tests with small fixture dex headers or zip files built in the test.
4. Run the release APKs through the existing launcher smoke test? Not required in this WP. State in the report whether the release build starts. Building is enough for CI.
5. Report the measured dex count and method references for the legacy release APK. If it does not fit one dex, the check must still be added. Then stop and report the numbers: the orchestrator will escalate to the architect per D-55 instead of loosening the check.

## Acceptance criteria

1. `cd android && ./gradlew assembleLegacyRelease assembleModernRelease assembleLegacyDebug assembleModernDebug test lint detektMain detektTest ktlintCheck animalsnifferMain` passes.
2. The dex check passes on the legacy release APK locally, and its unit tests pass.
3. actionlint is clean, and the style gate is clean.
4. No signing configuration, keystore or password appears anywhere.

## Notes from the orchestrator

- No emulators are needed. Never touch the owner's emulators or adb.
- Report under 20 lines: CHANGED PATHS, the keep rules with reasons, the dex numbers (release and debug, both flavors), commands with results.
