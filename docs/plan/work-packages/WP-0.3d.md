# WP-0.3d: Android gate cleanup after WP-0.3c (was FU-30), Codex trial

- Lane: A, Android
- Agent: Codex (`gpt-6-luna`), the first trial of an outside code agent (Q-40); review by wdt-code-reviewer as usual
- Path scope, and the only files you may change:
  - `android/build-logic/src/main/kotlin/wdt.static-analysis.gradle.kts`
  - `android/core/eventstream/src/test/kotlin/com/revik/wdt/eventstream/EventStreamTest.kt`
- Tags: build, test
- Depends on: WP-0.3c (committed 4d0b51a)

## Hard rules (the project's CLAUDE.md, shortened for this task)

1. Never run git commands that change anything: no commit, add, stash, checkout, switch, branch, reset, restore, rebase, merge, tag or push. Reading with `git diff` and `git status` is fine.
2. Change only the two files listed above. Do not create other files, except Gradle's own build output.
3. No comments in source code of any kind: no line comments, block comments, KDoc or TODO.
4. Full, unabbreviated names for everything you declare, for example `dependency` not `dep`, and `taskName` not `n`.
5. Kotlin lambdas always name their parameter, `{ task -> ... }`. Never use the implicit `it`.
6. Do not disable, suppress or baseline any check or test.

## Goal

Tidy up three small points that the WP-0.3c code review left open.

## Tasks

1. `wdt.static-analysis.gradle.kts`: `tasks.matching { ... }` realizes every task in the project when `check` resolves its dependencies. Replace both uses with the lazy Gradle 9.8 form `tasks.named { taskName -> ... }`, both for finding `check` and for the `detektMain` and `detektTest` dependencies. The behaviour must stay the same:
   - `check` depends on `detektMain` and `detektTest`;
   - `check` does not depend on the plain `detekt` task;
   - it works on JVM modules, on Android modules, and on the root project, which has no `check` task.
2. Same file: remove `source.setFrom(files("src"))` from the `detekt { }` block. It now only affects the plain `detekt` task, which no gate runs.
3. `EventStreamTest.kt` around line 171: `assertNotEquals<Any?>(null, unobservedStream)` is always true, because the type is non-null. Replace it with a real check of the same behaviour: after the `publish` that returns 0 (nobody is subscribed yet), start collecting `unobservedStream`, publish again, and assert that this later event arrives. Use the test's existing style (coroutines test, the existing helper functions). Do not add sleeps.

## Commands to run (from `android/`)

- `./gradlew -p build-logic test --tests '*DetektTypeResolutionTest*'`: must pass. These 6 tests prove the wiring.
- `./gradlew :core:eventstream:test`
- `./gradlew check --dry-run`, then confirm in the output that `detektMain` and `detektTest` are scheduled and the plain `:<module>:detekt` task is not.
- `./gradlew lint detektMain detektTest ktlintCheck animalsnifferMain`

## Report

Write a final message of at most 40 lines:
- what you changed in each file;
- each command with its result (pass or fail, plus the failing excerpt if any);
- the list of changed files.

## Outcome (filled by the orchestrator after the commit)
