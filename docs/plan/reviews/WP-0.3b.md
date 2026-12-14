# Reviews: WP-0.3b API 19 API-usage check for pure Kotlin modules (D-56)

## Engineer report (summary)

- Conventions: `wdt.kotlin-jvm-base` (common), `wdt.kotlin-jvm-module` (adds Animal Sniffer 1.29.2 via plugin 2.0.1, signature `gummy-bears-api-19:0.16.0`, main source set only), `wdt.kotlin-jvm-unshipped-module` (`jvm-peer`, `interop-tests`, `simulation`). Root plugin `wdt.module-boundaries` fails configuration when a module without the unshipped convention depends on one with it.
- TestKit (6 tests): Instant probe fails naming `java.time.Instant`; lambda plus string template passes; `check` runs `animalsnifferMain` only; unshipped convention has no task; two boundary cases. Mutations (`isIgnoreFailures = true`, boundary disabled) make the tests fail.
- Real defect found: `EventStream.kt:32` used `ConcurrentHashMap.computeIfAbsent` (API 24). Fixed with `putIfAbsent`. With the old call, `animalsnifferMain` fails, and the new API 19 test `LegacyEventStreamTest` fails on the device with `NoClassDefFoundError ... EventStream$$ExternalSyntheticLambda0`.
- Ignore list empty. Plugin deprecation warnings (`ReportingExtension.file`, Gradle 10; `Configuration.setVisible`, Gradle 11) come from `AnimalSnifferPlugin.groovy`.
- Results: full chain with `animalsnifferMain` successful twice (configuration cache reused); eventstream 11 tests; API 19 connected 5 tests, API 37 3 tests; style gate 16 files.
- Scope: `app/build.gradle.kts` one test-only line, accepted.

## wdt-code-reviewer, round 1

Pending.
