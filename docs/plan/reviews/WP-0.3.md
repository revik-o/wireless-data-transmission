# Reviews: WP-0.3 Android build skeleton

## Engineer report summary (wdt-android-engineer, 2026-12-14)

- Toolchain: AGP 9.5.3, Gradle 9.8.1, Kotlin 2.5.0, Metro 1.6.1 passed the full acceptance; the AGP 9.4.1 fallback was not needed. detekt 2.0.0-alpha.8 and ktlint 2.0.0 (plugin 15.0.1, `version.set("2.0.0")`) run.
- 18 modules per ARCHITECTURE.md section 2, `build-logic` convention plugins, catalogs `libs` and `legacyLibs` (legacy pins `strictly`). Metro wires `SessionStatusDescriber` into both flavors (Robolectric graph test). API 19 bytecode proof at JVM target 17 runs on the emulator.
- D-50: `core/eventstream` per-type buffers (64), non-suspending `publish` returning the subscriber count, `Flow<EventStreamOutcome<E>>` with `ReceivedEvent` and `EventStreamLagged(skippedEventCount)`; seven tests. Subscribing to an interface fails immediately.
- D-48: `generateLocaleConfig`, `localeFilters` (en, ru, uk), `unqualifiedResLocale=en-US`; both APKs list exactly `en-US`, `ru`, `uk` (aapt2 dump; instrumented test on API 19 and 37). The filter is not what limits the list; kept as a guard.
- Results: assemble both flavors, `./gradlew test` (0 failures, 0 skipped), `lint detekt ktlintCheck` (no baselines, `warningsAsErrors`, `HardcodedText` and `NewApi` errors, `lint` wired to all four variants), `connectedLegacyDebugAndroidTest` on API 19 (3 tests), `connectedModernDebugAndroidTest` on API 37 (2 tests), style gate 114 files.
- APK sizes: legacy debug 3,532,131 bytes, modern debug 12,453,188 bytes. Legacy dex method references 44,858 across two dex files (multidex).
- Host setup: SDK command-line tools 24.0, API 19 x86 image, `platforms;android-37.1`, AVD `WDT_API_19`; Gradle provisioned JDK 17 and 21 into `~/.gradle/jdks`. `sdkmanager` also downloaded an "Android CLI" that says it collects usage metrics.
- New platform pin: `androidx.tracing:tracing` 1.2.0 `strictly` (1.3.0 needs minSdk 21; without it the test runner crashed on API 19).
- Conflicts reported: Gradle daemon on JDK 21 because the Metro Gradle plugin 1.6.1 is Java 21 bytecode (D-39 says JDK 17; shipped modules stay toolchain and target 17); compileSdk 37.1 required by Compose UI 1.13.1; Kotlin package base `com.revik.wdt` because ktlint rejects the underscore (application ID stays `com.revik_o.wdt`); ktlint 2.0 forces SCREAMING_SNAKE for `const val` against CODING_STYLE.md (three private constants kept); instrumented tests use camelCase names (no backticks on API 19 dex).
- Other: legacy multidex is deprecated in AGP 9.4 and unsupported in AGP 11 (end of life for the legacy flavor's build); `ktlintCheck` and `detekt` do not cover `build-logic` (the style gate does); `SessionStatusDescriber` returns hard-coded English placeholder text; modern resolves androidx.core 1.18.0 transitively.
- Proposed CLAUDE.md commands: `./gradlew test` for all unit tests; `ANDROID_SERIAL=<emulator-id>` before connected tests when two emulators run.

## wdt-code-reviewer, round 1

Verdict: REQUEST_CHANGES

Blocking:

1. `android/ui-legacy/`, `android/ui-modern/`: no unit test (brief: one smoke unit test per module). Add a Robolectric test for `HomeViewRenderer` and a Compose test for `HomeScreen`.
2. `presentation/.../home/HomeViewState.kt:7` (and `HomeStateHolder.kt:19`, `HomeViewRenderer.kt:14`, `HomeScreen.kt:25`): `sessionDiagnostics: String` carries hard-coded English ("Session idle") to both UIs, untranslated; breaks D-33 and the presentation contract (text leaves as `UserText`). Smoke tests assert the English literal. Make it a `UserText` with strings in en, ru, uk; keep `SessionStatusDescriber` for the API 19 bytecode proof but not as UI text.
3. Unnamed single lambda parameters (implicit `it`, unused): `EventChannel.kt:30`, `EventStream.kt:27`, `SeededRandomSourceTest.kt:12-13`, `ModernHostActivity.kt:39`. Name them (CLAUDE.md rule 3).
4. `config/detekt/detekt.yml:6-12`: `LongParameterList` loosened (6 and 7 vs defaults 5 and 6) without justification; the `MagicNumber` block repeats defaults. Remove both; keep `LongMethod` 30 and `LargeClass` 200.

Non-blocking:

- `EventChannel.kt:22`: the signal is set while holding the lock; an `Unconfined` collector would run downstream on the publisher's thread with the lock held. Fix with a per-subscriber wake-up or document the dispatcher expectation.
- `EventStreamTest.kt`: add tests for `publish` returning 0 after the collector is cancelled, `subscribe()` without collecting registering nobody, an abstract class being rejected, and concurrent publishers. Line 133 uses a fully qualified `Flow`.
- `ChunkLayout.kt:4-5`: getter used to dodge ktlint's const naming; use one pattern after the architect's ruling.
- `WdtApplicationGraphTest.kt:19,28`: JVM unit tests may use backtick names; camelCase is only needed in androidTest.
- Release version in `wdt.android-application.gradle.kts:9-11,22` and `gradle.properties:7` (DRY).
- Catalog alias `androidx-test-ext-junit`: prefer `androidx-test-extension-junit`.
- Modern flavor gets androidx.core 1.18.0 transitively; declare 1.19.1 (rule 7).
- ktlint and detekt do not cover `build-logic/`; consider ktlint there.
- Missing VERSION_BASELINE.md rows: legacy test pins (runner 1.6.2, core 1.6.1, ext junit 1.2.1, tracing 1.2.0), modern test libraries, junit 4.13.2, coroutines-test 1.11.0, activity-compose, lifecycle-runtime-compose, foojay resolver 1.0.0.

Conflicts (technical view): JDK 21 daemon confirmed necessary (Metro gradle plugin 1.6.1 has major 65 class files); compileSdk 37.1 confirmed (ui-android 1.13.1 aar metadata); package `com.revik.wdt` with application ID `com.revik_o.wdt` sound; recommends allowing full-word SCREAMING_SNAKE for `const val`; camelCase test names limited to androidTest (DEX before format 040 rejects spaces).

Checks: assemble, `./gradlew test`, eventstream rerun (7 tests), `lint detekt ktlintCheck`, style gate (114 files) pass; legacy pins hold under `strictly`; instrumented results from the engineer not rerun.

Orchestrator direction: fix all four blocking items and the in-scope non-blocking items (EventChannel wake-up or documented expectation, the four EventStream tests and the import, one constant pattern: `const val` with full-word SCREAMING_SNAKE as the reviewer recommends unless the architect rules otherwise, backtick names in JVM tests, single release version, alias rename, declare androidx.core 1.19.1 in modern, ktlint on build-logic if simple). Baseline rows are the orchestrator's.

## Engineer round 1 fixes (summary)

- UI tests: `HomeViewRendererTest` (Robolectric) and `HomeScreenTest` (Compose).
- `sessionDiagnostics: String` replaced by `sessionStatus: UserText` (`SessionStatusLabel`), strings in en, ru, uk covered by locale parity; new `CurrentSessionStatus` singleton in `core/session` (`StateFlow`, `report()`); `SessionStatusDescriber` kept only for the API 19 proof; smoke tests compare against `R.string.session_status_idle`.
- All implicit-`it` lambdas named; detekt `LongParameterList` and `MagicNumber` blocks removed.
- `EventChannel`: per-subscriber conflated wake-up channel signalled outside the lock; four new EventStream tests (cancelled collector, unsubscribed flow, abstract class, 4 x 1000 concurrent publishes).
- Constants `const val` SCREAMING_SNAKE; JVM unit tests use backtick names; one release version in `gradle.properties`; alias `androidx-test-extension-junit`; androidx.core 1.19.1 declared in `ui-modern`; ktlint now covers `build-logic` scripts (root `build.gradle.kts` forwards the tasks; main source set limited to `*.kt` to skip generated accessors).
- D-51 `NewApi` guard for `core/*` not achievable with `com.android.lint`: a JVM module has no minSdk, so `java.time.Instant.now()` was not flagged (the same probe in `platform` fails as expected). Plugin, lint.xml and probe reverted. Proposal: animalsniffer or a comparable API 19 signature check (architect decision; split out as WP-0.3b).
- Results: `assembleLegacyDebug assembleModernDebug test lint detekt ktlintCheck` successful, 54 unit tests; connected tests API 19 (3) and API 37 (2) pass, one emulator at a time; style gate 119 files.

## wdt-code-reviewer, round 2

Verdict: REQUEST_CHANGES

Seven of eight round 1 findings fixed.

Blocking:

1. `build-logic/build.gradle.kts:23-29`: ktlint on build-logic checks no files (`runKtlintCheckOverMainSourceSet NO-SOURCE`, KotlinScripts NO-SOURCE). Everything in `src/main/kotlin` is `*.gradle.kts`, so `include("**/*.kt")` matches nothing, and `withType<BaseKtLintCheckTask>()` also replaced the KotlinScripts task's sources. Fix: configure only the source-set check and format tasks with `fileTree("src/main/kotlin") { include("**/*.kts") }`, leave the KotlinScripts task alone, and show the main source set task running (not NO-SOURCE) and passing; or remove the setup and correct the summary.
2. `presentation/.../home/HomeStateHolder.kt:14-22`: reads `currentSessionStatus.status.value` once at construction and exposes a StateFlow that never changes; later `report()` calls never reach the UI. Breaks CLAUDE.md rule 5 and sets the pattern for every state holder. Fix: derive the view state from the stream (`currentSessionStatus.status.map { sessionStatus -> HomeViewState(...) }`, as Flow or StateFlow) and add a test that reporting `Connecting("Laptop")` emits the matching view state.

Non-blocking:

- `EventStream.kt:25`: `@Suppress("UNCHECKED_CAST")` (compiler warning) can be removed with `ConcurrentHashMap<Class<*>, EventChannel<Any>>` and `eventClass.cast(...)` in `subscribeTo`.
- `ui-modern/build.gradle.kts:27`: `ui-test-manifest` 1.13.1 (debugImplementation) needs a VERSION_BASELINE.md row.
- `WdtApplicationGraphTest`: consider asserting two injected activities share one `CurrentSessionStatus`.
- Root `android/build.gradle.kts` and `settings.gradle.kts` are not covered by ktlint (the style gate covers them).

Answers: `CurrentSessionStatus` is a Metro `@SingleIn(AppScope::class)` class injected through constructors, which is the right shape; the EventChannel wake-up redesign has no lost wake-up or harmful race (detailed analysis in the reviewer's report); no implicit `it`, comments, lint suppressions or baselines remain.

Checks: assemble, `./gradlew test` (54), `lint detekt ktlintCheck`, style gate (119 files) pass; instrumented tests not rerun.

Orchestrator direction: fix both blocking items; remove the `UNCHECKED_CAST` suppression with `eventClass.cast`; add the shared-instance assertion; ktlint on the root scripts if the same plugin setup covers them simply. Baseline row is the orchestrator's.

## Engineer round 2 fixes (summary)

- ktlint on build-logic: only the main source set tasks get `fileTree("src/main/kotlin") { include("**/*.kts") }`; KotlinScripts untouched. With `--rerun-tasks` both tasks run and pass; deliberate violations (wildcard import in `wdt.metro.gradle.kts`, blank lines in build-logic and root `settings.gradle.kts`) failed, then passed after revert. Earlier round 1 "passes" came from stale reports.
- `HomeStateHolder.viewState` is a `Flow` mapped from `CurrentSessionStatus.status`, plus `initialViewState` for Compose; legacy collects with `flowWithLifecycle` (lifecycle 2.8.7), modern with `collectAsStateWithLifecycle`. New tests: `HomeStateHolderTest` status change, Robolectric `LegacyHomeStatusUpdateTest` and `ModernHomeStatusUpdateTest`, instrumented status-update tests in both flavors. Mutation to a one-shot `flowOf` failed all three unit tests.
- `UNCHECKED_CAST` suppression removed (`eventClass.cast`); `WdtApplicationGraphTest` proves one shared `CurrentSessionStatus` (new graph accessor `currentSessionStatus`); root scripts under ktlint through `wdt.static-analysis`.
- detekt `FunctionNaming` excludes extended with `**/testLegacy/**` and `**/testModern/**` (defaults match only `test`), per D-54 backtick JVM test names.
- Results: full chain successful, 59 unit tests; connected API 19 (4) and API 37 (3) pass; style gate 121 files.

## wdt-code-reviewer, round 3

Verdict: REQUEST_CHANGES (one item; the reviewer states no further full round is needed once it is fixed)

Blocking:

- `app/src/androidTestLegacy/kotlin/com/revik/wdt/app/LegacyLauncherSmokeTest.kt:45`: `scenario.onActivity { currentSessionStatus.report(...) }` leaves its single parameter unnamed (CLAUDE.md rule 3). Fix: `scenario.onActivity { launcherActivity -> ... }`.

Verified fixed by the reviewer with fresh runs and scratch-copy mutation probes: ktlint on build-logic and the root scripts (all three probes failed their check); `HomeStateHolder` follows `CurrentSessionStatus` (a one-shot `flowOf` fails three tests).

Judgements: detekt `FunctionNaming` excludes are the built-in default plus the flavor JVM test source sets, a sound application of D-54; the test-only graph accessor `currentSessionStatus` is acceptable as the seam for WP-1.x session code; `initialViewState` plus `viewState` is sound until state holders get a scope (follow-up: one StateFlow per state holder); the instrumented `finally` reset is correct and necessary.

Non-blocking: build-logic compilation prints AGP multidex deprecation warnings (covered by D-55).

Checks: full chain with `--rerun-tasks` (775 tasks) successful, 59 unit tests, style gate 121 files, no suppressions, baselines or comments.

Orchestrator decision: the three-round escalation to the architect is not used. Its purpose is a wrong brief or decision, and the remaining item is a one-token style fix with both design findings verified. The engineer fixes it and the reviewer confirms the single item.

## wdt-code-reviewer, round 3 confirmation

Verdict: APPROVE

- `LegacyLauncherSmokeTest.kt:45` now names its parameter (`launcherActivity`); it is the only file changed since round 3. Reviewer search of the 93 Kotlin files found no other unnamed single parameter.
- 121 intent-to-add paths, all inside `android/`; style gate clean; `:app:ktlintCheck :app:detekt :app:compileLegacyDebugAndroidTestKotlin --rerun-tasks` successful; round 3 full-chain and probe results still hold. Engineer: API 19 connected tests 4 passed.
- Non-blocking follow-ups: one StateFlow per state holder in WP-2.x and the test-only graph accessor (FU-12); multidex deprecation warnings in build-logic (D-55).
