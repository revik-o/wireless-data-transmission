# WP-1.2d: Kotlin `core/conformance` module (D-77)

- Owner agent: wdt-devops-engineer
- Lane: E (exclusive)
- Path scope: `android/core/conformance/` (new), `android/settings.gradle.kts`, `android/build-logic/`, `android/app/build.gradle.kts` (androidTest dependency only), `android/gradle/libs.versions.toml` (test libraries only), `.github/scripts/` and `.github/workflows/` (release APK check and emulator job wiring only)
- Tags: build, test
- Depends on: WP-1.2j (78bea57)

## Scope (D-77 in docs/architecture/DECISIONS.md is the spec; also D-56, D-44, CLAUDE.md commands)

1. Module `android/core/conformance` with `wdt.kotlin-jvm-module` (API 19 check on its main classes). Depends only on shipped `core/*` modules and test libraries.
2. The build copies `docs/protocol/vectors/` into the module's resources at build time (no checked-in copy). The JVM reads them from the classpath, the instrumented tests from the test APK.
3. Vector loaders: one small typed loader per vector set (messages, noise, sas, records, discovery, paths, digests, resume, qr, reliability, scenarios, trace), using only APIs that exist on API 19 and the existing JSON dependency of `core/*` if there is one (otherwise report and propose, do not add a JSON library on your own). A self-test that every vector file in the copy loads, its `protocolRevision` equals the newest PROTOCOL.md revision, and the case counts match the files.
4. `wdt.module-boundaries`: a new rule fails Gradle configuration when any configuration other than `testImplementation` of `core/*` modules and `androidTestImplementation` of `app` depends on `core/conformance`. TestKit test for the rule in build-logic.
5. Release check: `.github/scripts/` fails when the module's package appears in a release APK's classes (extend `apk_dex_report.py` or add a script with unittest tests); wire it into the Android workflow after the release build.
6. `app` `androidTestImplementation` for both flavors; a minimal instrumented test that runs the loader self-test. Running it locally needs an emulator: only if you can start your own AVD under `~/.cache` with its own ADB server port (never the owner's emulators or ADB on 5037, never `/tmp`, which is nearly full). Otherwise rely on the `Android emulator` CI workflow and say so.
7. Later WPs (1.4 onward) add suites; this WP adds none beyond the loader self-test.

## Acceptance

`cd android && ./gradlew test lint detektMain detektTest ktlintCheck animalsnifferMain assembleLegacyRelease assembleModernRelease`, the release APK check on both APKs, `python3 -B -m unittest discover -s .github/scripts/tests`, style gate clean on the scope. Report under 12 lines: CHANGED PATHS, commands with results, NEW DEPENDENCIES, what could not run locally.
