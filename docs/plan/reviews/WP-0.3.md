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

Pending.
