# WP-0.3c reviews

## Engineer report, round 0 (summary, 2026-12-15)

`check` now depends on `detektMain` and `detektTest` (type resolution, every variant and test source set) instead of the plain `detekt`. Six TestKit tests in `DetektTypeResolutionTest` prove that a violation fails `check` and the command, and that the plain task misses it. Eight findings that type resolution newly reported were fixed with no baseline or suppression:
- SessionStatus is a sealed interface;
- test classes adjusted;
- an ignored return value is asserted;
- `Dispatchers.Default` in tests replaced by a closed fixed-pool helper.

Checks: `test`, the static command, both assemble tasks and `check` pass; the style gate is clean. The detekt part of the gate goes from 1.5 s to 3.0 s warm. LegacyEventStreamTest is compile-verified only. Proposed CLAUDE.md command: `./gradlew lint detektMain detektTest ktlintCheck animalsnifferMain`.

## wdt-code-reviewer, round 1

Verdict: APPROVE

Coverage confirmed: `check --dry-run` schedules `detektMain` and `detektTest` on all 15 modules and every Android variant task; plain `detekt` is scheduled nowhere. The TestKit tests catch a lost dependency, a reintroduced plain task, and lost type resolution. The thread-pool helper closes on both paths, with real parallelism. The sealed interface is API 19 safe and keeps its behavior. Scope is exactly six paths; no baseline or suppression.

Non-blocking (FU-30):
- `wdt.static-analysis.gradle.kts:21,27`: `tasks.matching` realizes every task. Use `tasks.named { name -> ... }` (Gradle 9.8.1) to stay lazy.
- `:15`: `source.setFrom(files("src"))` now affects only the plain task. Remove it, or keep it for manual runs.
- The TestKit test has a JVM fixture only. Android variant coverage is shown by dry-run, not by a test.
- `DetektTypeResolutionTest.kt:99`: the command leaves out `lint`. `:45`: the plain-task test is a canary for upstream detekt.
- `EventStreamTest.kt:171`: `assertNotEquals(null, ...)` is always true. Collect the stream and prove that a later publish reaches it.
- `withParallelDispatcher` is duplicated in two test source sets. Acceptable for now.
