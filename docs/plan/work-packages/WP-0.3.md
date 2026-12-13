# WP-0.3: Android build skeleton

- Owner agent: wdt-android-engineer (the plan names devops then android; the whole WP sits in `android/`, so lane A does it alone and lane B can run in parallel)
- Lane: A android
- Path scope: `android/` only. Host setup outside the repository is allowed as listed under "Host setup".
- Tags: none
- Depends on: WP-0.1 (e44a4ab), WP-0.2 (1beebb8), decisions D-38 to D-44 (47042fd)
- Size estimate: L

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. The engineer does not commit. The orchestrator commits after the reviews.

## Goal

`android/` is a working Gradle build with every module from ARCHITECTURE.md section 2, two product flavors (`legacy` minSdk 19 with a View placeholder, `modern` minSdk 24 with a Compose placeholder), Metro wiring one sample service, and lint, detekt and ktlint running clean. Both APKs start on an emulator: API 19 for legacy and API 37 for modern.

## Scope

- Gradle wrapper and settings. Toolchain per D-39: first try AGP 9.5.3 with Gradle 9.8.1. Adopt it only if the whole acceptance below passes, including both emulator tests. Otherwise use the sourced set: Kotlin 2.5.0, Metro 1.6.1, AGP 9.4.1, Gradle 9.8.1, Build-Tools 36.0.0, compileSdk and targetSdk 37. Report which set won and why.
- JDK 17 everywhere (D-39): the Gradle daemon (daemon JVM criteria), Kotlin and Java toolchains, bytecode target 17 in every module. The host only has JDK 27. Use Gradle's toolchain and daemon-JVM auto-provisioning (foojay resolver) for JDK 17; never point the build at JDK 27.
- `build-logic` convention plugins: Kotlin JVM module, Android library, Android application with flavors, Metro, lint, detekt (2.0.0-alpha.8, exact pin, D-40), ktlint (2.0.0, group `io.github.ktlint.core`, through the ktlint Gradle plugin; if the plugin cannot run ktlint 2.0, stop and report rather than downgrading silently).
- Version catalogs `libs` (modern) and `legacyLibs` (legacy pins) from `docs/research/VERSION_BASELINE.md`. Legacy pins are held with `strictly` constraints (D-38).
- Every module of ARCHITECTURE.md section 2, including `localization` (D-33) and excluding nothing: `core/eventstream`, `core/protocol`, `core/crypto`, `core/session`, `core/discovery`, `core/transfer`, `core/simulation`, `core/jvm-peer`, `core/clipboard`, `core/telephony`, `core/interop-tests`, `localization`, `data/persistence`, `platform`, `presentation`, `ui-modern`, `ui-legacy`, `app`. Each has one meaningful smoke test. Dependency direction exactly as ARCHITECTURE.md section 2.
- `localization`: an English, Russian and Ukrainian `strings.xml` with the app name per D-27 ("Wireless Data Transmission") and one placeholder string, plus a unit test that fails when the three locales do not have the same keys. Lint `HardcodedText` is an error.
- `presentation`: a minimal pure-Kotlin back stack of typed destinations (D-41) with one destination and a test. `ui-modern` renders it with Navigation 3; `ui-legacy` renders it in a single activity without a navigation library.
- Metro application graph in `app` wiring one sample service from a `core` module into both placeholders.
- Legacy flavor: multidex. Modern flavor: Compose with Material 3, dark theme only (D-34).
- API 19 bytecode proof (D-39): a `core/*` class using lambdas, a sealed class hierarchy and string templates, called from the legacy placeholder, exercised by the API 19 instrumented smoke test.
- BouncyCastle `bcprov-jdk15to18` 1.87 (D-42) may be declared in `core/crypto` but needs no code yet.
- One instrumented smoke test per flavor: the launch activity starts and shows the placeholder text from `localization`.

## Host setup (outside the repository, allowed for this WP)

- Install the Android SDK command-line tools into `~/Android/Sdk/cmdline-tools/latest`, then with `sdkmanager` the API 19 x86 system image (`system-images;android-19;default;x86`) and create an AVD for it. An API 37 AVD (`Medium_Phone_API_37.0`) already exists. Do not use sudo and change nothing outside the home folder. List everything installed in the report.
- If the API 19 emulator cannot boot on this host, report the exact error. Do not mark the test as skipped.

## Out of scope

- Everything outside `android/`: CI workflows (WP-0.5), design tokens (WP-0.6), real feature code, Noise (WP-0.S1).
- Comments of any kind, including in Gradle scripts, XML resources and configuration files (CLAUDE.md rule 1).

## Inputs to read

- `docs/style/CODING_STYLE.md`
- `docs/architecture/ARCHITECTURE.md` sections 2, 9 and 10
- `docs/architecture/DECISIONS.md` D-03, D-11, D-27, D-33, D-34, D-38 to D-42
- `docs/research/VERSION_BASELINE.md` (toolchain set, Android libraries, Pins notes)
- `docs/architecture/ANDROID_PLATFORM_MATRIX.md`
- `docs/knowledge/LESSONS_LEARNED.md`

## Acceptance criteria

1. `cd android && ./gradlew assembleLegacyDebug assembleModernDebug` succeeds.
2. `./gradlew testLegacyDebugUnitTest testModernDebugUnitTest` and the JVM module tests pass, including the locale parity test.
3. `./gradlew lint detekt ktlintCheck` passes with no baseline files and no suppressed rules.
4. `./gradlew connectedLegacyDebugAndroidTest` passes on the API 19 emulator and `connectedModernDebugAndroidTest` on the API 37 emulator.
5. The report includes both APK sizes and the legacy dex method count.
6. `python3 tools/style-gate/style_gate.py check --changed --scope=android` passes.
7. The commands in CLAUDE.md's table for Android work as written, or the report proposes the exact new text.

## Required tests

- One smoke unit test per module; locale parity test; back stack test; instrumented smoke test per flavor.
- Reliability: none.

## Commands to run

- `cd android && ./gradlew assembleLegacyDebug assembleModernDebug`
- `cd android && ./gradlew testLegacyDebugUnitTest testModernDebugUnitTest`
- `cd android && ./gradlew lint detekt ktlintCheck`
- `cd android && ./gradlew connectedLegacyDebugAndroidTest` (API 19) and `connectedModernDebugAndroidTest` (API 37)
- `python3 tools/style-gate/style_gate.py check --changed --scope=android`

## Notes from the orchestrator

- Lesson on file: Android multicast cannot be tested between the emulator and the host. It is not relevant here, but do not add discovery tests.
- Register new files with `git add --intent-to-add -- <path>` (ENGINEERING_WORKFLOW.md), never `git add -N .` over the whole tree: the desktop engineer is working in `desktop/` in parallel and the researcher in `docs/research/`.
- The Gradle wrapper JAR is binary and excluded from the style gate (`**/gradle/wrapper/**`).
- Report NEW DEPENDENCIES with exact versions for VERSION_BASELINE.md, and any version that had to differ from the baseline as a conflict.

---

## Outcome (filled by the orchestrator after the commit)

- Commit SHA:
- CI run:
- Review rounds:
- Follow-ups created:
