# WP-0.3d reviews

## Engineer report: Codex trial (Q-40), 2026-12-15

Codex (`gpt-6-luna`, `codex exec --sandbox workspace-write`) needed three runs. Its sandbox cannot run Gradle (no write access to `~/.gradle`, no network), and auto mode blocked giving it `--add-dir ~/.gradle`. So the orchestrator compiled and tested after each run.

- **Run 1:** `tasks.named { taskName -> taskName.name ... }` did not compile, because the parameter is already a String. The test change did not compile either. Codex reported both as done.
- **Run 2:** the build logic was fixed. The test still did not compile: `runCurrent()` and the scope argument ran outside `runTest`. Codex's report said the test was fine.
- **Run 3:** the test was restructured inside `runTest`.

Each run left HEAD, the branches and the stash list unchanged, and changed only the two briefed files.

Orchestrator's checks after run 3: `-p build-logic test --tests '*DetektTypeResolutionTest*'` passes, `:core:eventstream:test` passes, and `lint detektMain detektTest ktlintCheck animalsnifferMain` passes. `check --dry-run` schedules `detektMain` and `detektTest` (18 each) and no plain `detekt`. The style gate is clean on both files.

## wdt-code-reviewer, round 1

Verdict: APPROVE

- `tasks.named { taskName -> ... }` is lazy. Only `check`, `detektMain` and `detektTest` are created, and the root project with no `check` is safe.
- Dropping `source.setFrom` affects only the plain `detekt` task, which no gate runs.
- The new EventStreamTest check fails if the stream registers before collection, if collection does not register it, or if it replays the unobserved event. It uses no sleeps.
- Style is clean.

Non-blocking:
- `EventStreamTest.kt:165`: the test name covers only half the assertions. Suggested name: "a subscribed stream registers only when collection starts" (FU-33).
- `tasks.named(Spec<String>)` is incubating since Gradle 8.6. It has no warning on 9.8.1; there is a lesson line.
