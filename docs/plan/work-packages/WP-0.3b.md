# WP-0.3b: API 19 API-usage check for pure Kotlin modules (D-56)

- Owner agent: wdt-android-engineer
- Lane: A android
- Path scope: `android/build-logic/`, `android/gradle/libs.versions.toml`, `android/gradle/legacyLibs.versions.toml` (only if a catalog entry must live there), `android/build.gradle.kts`, `android/settings.gradle.kts`, the `build.gradle.kts` of `android/core/*` and `android/presentation`, and a temporary probe file in one `core/*` module and in `presentation` (removed before reporting); scope extension 2026-12-14: `android/core/eventstream/src/main/kotlin/com/revik/wdt/eventstream/EventStream.kt` to fix the API 24 `ConcurrentHashMap.computeIfAbsent` call the check found, and `android/app/src/androidTestLegacy/` for an API 19 event stream test; and `android/app/build.gradle.kts` for one `androidTestLegacyImplementation(project(":core:eventstream"))` line (accepted after the report: no shipped module depends on `core:eventstream` yet); and `android/gradle.properties` for the owner's `org.gradle.tooling.parallel=true` line added by Android Studio, comment removed (accepted in review round 2)
- Tags: none
- Depends on: WP-0.3 (Android build skeleton), committed
- Size estimate: S

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. The engineer does not commit. The orchestrator commits after the reviews.

## Goal

After this WP, `core/*` and `presentation` cannot use a Java API that Android 4.4 (API 19) lacks without failing the build. Animal Sniffer checks their compiled main classes against the Android API 19 signature. A Gradle TestKit test proves that the check fails on a violation and passes without one, so it cannot quietly stop working.

## Scope

- Apply the Gradle plugin `ru.vyarus.animalsniffer` 2.0.1 in the `wdt.kotlin-jvm-module` convention.
  - Set `toolVersion` to Animal Sniffer 1.29.2.
  - Use the signature `com.toasttab.android:gummy-bears-api-19:0.16.0@signature`, the plain signature, not a desugaring variant.
  - Set `isIgnoreFailures = false` and `failWithoutSignatures = true` explicitly.
  - Check only the main source set. `animalsnifferTest` must not run as part of `check`.
- Add a separate convention without the check for the JVM-only modules `core/jvm-peer`, `core/interop-tests` and `core/simulation`. Switch those modules to it.
  - No Android module may depend on these three modules. Show that none does today.
  - Add a check that fails the build if an Android module ever depends on one, if this is simple to add. Otherwise report how you would do it.
- Ignore list: the researcher found that dependency classes (Kotlin stdlib, kotlinx, BouncyCastle) and Kotlin's `invokedynamic` bootstraps (`LambdaMetafactory`, `StringConcatFactory`) are not reported. Keep the ignore list empty unless the real build reports something.
  - Any entry you need goes in one place in `build-logic`.
  - List each entry in your report with its reason.
- Add a Gradle TestKit test in `build-logic` (`src/test`). It builds a throwaway project that applies `wdt.kotlin-jvm-module` and contains a call to `java.time.Instant.now()`.
  - That build must fail, and the build output or `build/reports/animalsniffer/main.text` must name `java.time.Instant`. The Gradle exception only carries a count, so assert on the output or the report.
  - A second throwaway project with no such call, but with a non-inline lambda and a string template, must succeed.
  - The test runs as part of `./gradlew test` from `android/`. Forward the task to the included build if needed, the way `ktlintCheck` is forwarded.
- Make `animalsnifferMain` run from the root as `./gradlew animalsnifferMain`, across all checked modules.

## Out of scope

- Any change to production Kotlin code in `core/*` or `presentation`, apart from the temporary probes. If the real code violates the signature, report it and do not fix it.
- Android library modules: they keep lint `NewApi`.
- CI workflows. That is WP-0.5.
- `docs/`, `CLAUDE.md`, `VERSION_BASELINE.md`. Propose any text in your report.

## Inputs to read

- `docs/style/CODING_STYLE.md`
- `docs/architecture/DECISIONS.md` D-56, D-51, D-42, D-44, D-38
- `docs/architecture/ANDROID_PLATFORM_MATRIX.md`, the Build section
- `docs/research/VERSION_BASELINE.md`, the section "API 19 check for pure Kotlin modules (D-56)"
- `docs/knowledge/LESSONS_LEARNED.md`
- `docs/plan/reviews/WP-0.3.md`, for the failed lint attempt

## Acceptance criteria

1. Adding `java.time.Instant.now()` to the main code of one `core/*` module makes `./gradlew animalsnifferMain` fail with output naming `java.time.Instant`. The same holds for `presentation`. Removing the probes makes it pass. Show all four runs in the report.
2. `./gradlew check` on a checked module depends on `animalsnifferMain`. Show this with `--dry-run`, or with a task list from a run.
3. The TestKit test passes, and both of its cases assert what is described above.
4. `core/jvm-peer`, `core/interop-tests` and `core/simulation` do not run the check, and the WP-0.3 interop and simulation tests still pass.
5. `./gradlew assembleLegacyDebug assembleModernDebug test lint detekt ktlintCheck animalsnifferMain` succeeds. The configuration cache stays usable, so a second run reuses it. Report any configuration cache problem the plugin causes.
6. No suppressions, no baselines and no comments. The style gate is clean.

## Required tests

- The TestKit test in `build-logic`, with a failing case and a passing case.
- Reliability: none.

## Commands to run

- `cd android && ./gradlew assembleLegacyDebug assembleModernDebug test lint detekt ktlintCheck animalsnifferMain`
- the four probe runs from acceptance criterion 1
- `PYTHONPATH=/tmp/claude-1001/s/486527174779/scratchpad/pydeps python3 tools/style-gate/style_gate.py check --changed --scope=android`

Instrumented tests are not needed, because nothing in the APKs changes. If any dependency of an APK changes anyway, run them as in CLAUDE.md, one emulator at a time.

## Notes from the orchestrator

- **Gradle 9 support:** the plugin README documents Gradle 7 to 8 only. The researcher ran 2.0.1 on Gradle 9.8.1 with the configuration cache and it worked. `printAnimalsnifferTasks` fails under the configuration cache; it is a debug-only task, so do not use it.
- **Deprecation warnings:** the researcher saw Gradle deprecation warnings (`ReportingExtension.file(String)`, removed in Gradle 10), probably coming from the plugin. Report whether they appear in our build and where they come from. Do not hide them.
- **What the check covers:** gummy-bears includes the methods that D8 backports at minSdk 19, such as `Integer.hashCode(int)` and `List.of`. That is intended. It still rejects `java.time`, `Optional`, `java.util.stream` and `java.util.function`.
- **Proving checks work:** a check that reports nothing proves nothing. WP-0.3 found two such cases: the lint guard, and ktlint on build-logic. Every new check needs a failing case shown.
- **Report:** CHANGED PATHS, COMMANDS RUN with results, NEW DEPENDENCIES, and SHARED FILE CHANGES PROPOSED. The latter includes the CLAUDE.md static checks command.

---

## Outcome (filled by the orchestrator after the commit)

- Commit SHA:
- CI run:
- Review rounds:
- Follow-ups created:
