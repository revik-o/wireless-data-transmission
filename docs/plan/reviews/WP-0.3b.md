# Reviews: WP-0.3b API 19 API-usage check for pure Kotlin modules (D-56)

## Engineer report (summary)

- Conventions: `wdt.kotlin-jvm-base` (common), `wdt.kotlin-jvm-module` (adds Animal Sniffer 1.29.2 via plugin 2.0.1, signature `gummy-bears-api-19:0.16.0`, main source set only), `wdt.kotlin-jvm-unshipped-module` (`jvm-peer`, `interop-tests`, `simulation`). Root plugin `wdt.module-boundaries` fails configuration when a module without the unshipped convention depends on one with it.
- TestKit (6 tests): Instant probe fails naming `java.time.Instant`; lambda plus string template passes; `check` runs `animalsnifferMain` only; unshipped convention has no task; two boundary cases. Mutations (`isIgnoreFailures = true`, boundary disabled) make the tests fail.
- Real defect found: `EventStream.kt:32` used `ConcurrentHashMap.computeIfAbsent` (API 24). Fixed with `putIfAbsent`. With the old call, `animalsnifferMain` fails, and the new API 19 test `LegacyEventStreamTest` fails on the device with `NoClassDefFoundError ... EventStream$$ExternalSyntheticLambda0`.
- Ignore list empty. Plugin deprecation warnings (`ReportingExtension.file`, Gradle 10; `Configuration.setVisible`, Gradle 11) come from `AnimalSnifferPlugin.groovy`.
- Results: full chain with `animalsnifferMain` successful twice (configuration cache reused); eventstream 11 tests; API 19 connected 5 tests, API 37 3 tests; style gate 16 files.
- Scope: `app/build.gradle.kts` one test-only line, accepted.

## wdt-code-reviewer, round 1

Verdict: REQUEST_CHANGES

Blocking:

- `build-logic/build.gradle.kts:31-37`: the TestKit task receives the version catalog only as a path string, so its contents are not a task input. Mutation `gummyBears = "9.9.9"` left `:build-logic:test` UP-TO-DATE (and could come FROM-CACHE in CI) while `--rerun-tasks` failed 2 tests. A signature or tool bump would skip the guard test. Fix: declare the catalog as an input file with `PathSensitivity.NONE`; optionally pass paths through a `CommandLineArgumentProvider` with the Gradle user home `@Internal`.

Non-blocking:

- `ModuleBoundariesTest.kt:13`: only `implementation` is tested; limiting the plugin to `implementation` survives. Add failing cases for `api`, `testImplementation`, `runtimeOnly` and a passing case for unshipped depending on shipped.
- `wdt.module-boundaries.gradle.kts:15`: stricter than D-56 (also rejects test-only dependencies from shipped modules on unshipped ones). Defensible; record in D-56 (orchestrator).
- `EventStream.kt:31-34`: fix is race-correct; add a test racing many first subscriptions of a new type, then one publish reaching all.
- `ThrowawayBuild.kt:63`: use `invariantSeparatorsPath` for the path in the generated script (Windows).
- `ThrowawayBuild.kt:21`: two nullable parameters that only work together; use one value or a separate `source(...)` call.

Confirmed: wiring (plain signature, failures not ignored, main source set only, `check` dependency, root task over 9 modules), mutations caught (ignoreFailures, checkTestSources, Instant probe, old computeIfAbsent, app test dependency on jvm-peer), real `invokedynamic` in the passing case, no configuration-time cost, convention split, `core:eventstream` only on the legacy androidTest classpath, style and scope clean.

Orchestrator direction: fix the blocking item and all non-blocking code items. D-56 wording goes to the architect.

## Engineer round 1 fixes (summary)

- `build-logic/build.gradle.kts`: `TestKitLocations` `CommandLineArgumentProvider`; catalog `@InputFile @PathSensitive(NONE)`, Gradle user home `@Internal`. Proof: UP-TO-DATE, then `gummyBears = "9.9.9"` executes and fails 2 tests, revert gives FROM-CACHE.
- `ModuleBoundariesTest`: failing cases for `implementation`, `api`, `testImplementation`, `runtimeOnly`; passing case unshipped on shipped (5 tests).
- `EventStreamTest`: 50 rounds of 32 concurrent first subscribers on `Dispatchers.Default`, final publish returns 32; a racy `channels[eventClass] = createdChannel` variant times out.
- `ThrowawayBuild`: `invariantSeparatorsPath`; `module(...)` and `source(...)` split.
- Owner's `android/gradle.properties` line `org.gradle.tooling.parallel=true` (added by Android Studio) folded in, comment removed. Property present in the Gradle 9.8.1 launcher; Android Studio known-issues page describes it as parallel model fetching during IDE sync on Gradle 9.4+.
- Results: full chain with `animalsnifferMain` successful twice (configuration cache reused); build-logic 9 tests; eventstream 12 tests; style gate 18 files; `./gradlew help` after the properties change.

## wdt-code-reviewer, round 2

Verdict: APPROVE

- Blocking item verified in a scratch copy: a catalog version change makes `:build-logic:test` execute (2 of 9 fail with a fake signature version); after revert FROM-CACHE; the cache key holds the catalog by content only (`IGNORED_PATH`), no machine paths, and the entry is relocatable.
- Boundary mutation "limit to implementation" now fails 2 tests; race mutations (plain overwrite, ignoring the `putIfAbsent` result) fail the concurrency test; the concurrency test passed 20 of 20 reruns.
- `org.gradle.tooling.parallel=true` is harmless for command-line builds and CI (Tooling API model fetching during IDE sync only); record it as a scope extension.
- Non-blocking: `subscriberIndex` named but unused in the new EventStream test; boundary rule stricter than D-56 (recorded in D-56 by FU-13, c9296ab).
- Checks: style gate 18 files; full chain with `animalsnifferMain` twice (configuration cache reused); build-logic 9 tests and eventstream 12 tests with `--rerun-tasks`.
