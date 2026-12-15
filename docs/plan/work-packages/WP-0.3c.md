# WP-0.3c: detekt type resolution in the Android gate (was FU-22)

- Lane: A, Android
- Agent: wdt-android-engineer
- Path scope: `android/` only (mainly `android/build-logic/` and `android/config/detekt/`)
- Tags: build
- Depends on: WP-0.3, WP-0.3b (committed)

## Goal

detekt rules that need type resolution, such as `ForbiddenMethodCall`, which WP-1.4 relies on, must fail the normal Android gate. Today they are skipped without any warning: `check` and the CLAUDE.md static-checks command run only the plain `detekt` task, and that task has no type resolution.

## Scope

- `wdt.static-analysis` convention (`android/build-logic/src/main/kotlin/wdt.static-analysis.gradle.kts`): wire `detektMain` and `detektTest` into `check` on JVM modules. On Android modules, wire the per-variant `detekt<Variant>` tasks (main and test sources) into `check`.
- Decide whether the plain `detekt` task stays in `check`. Remove it if the type-resolution tasks cover the same sources, so each file is not analysed twice. Keep the gate's run time reasonable.
- Prove that a type-resolution rule fires: a build-logic TestKit test with a fixture project containing a deliberate violation of a type-resolution rule. The test must fail the build through `check`, and through the command the orchestrator will put into CLAUDE.md.
- Fix any real findings the newly active rules report in the existing code. Do not baseline or suppress them. If a finding cannot be fixed inside this scope, report it.

## Out of scope

- Adding `ForbiddenMethodCall` entries for crypto APIs (WP-1.4).
- CI workflows (WP-0.5).

## Inputs to read

- `docs/research/FU-19-tray-crypto-lint.md` section 6 only (the detekt 2.0.0-alpha.8 task behaviour, tested in a scratch project).
- `docs/architecture/DECISIONS.md` D-56 (module boundaries and the unshipped convention) and D-39 (detekt pin), only if you touch those areas.
- `docs/style/CODING_STYLE.md` only for naming rules in new Kotlin build code.

## Acceptance criteria

1. `./gradlew check` runs detekt with type resolution on every Kotlin source set in all modules, both flavors.
2. The TestKit test shows that a type-resolution violation fails the build, and that a clean fixture passes.
3. Static checks pass, and the command for them is given in one line for CLAUDE.md, replacing `./gradlew lint detekt ktlintCheck animalsnifferMain` if it changes.
4. No rule disabled, no baseline file added, no suppression annotations.

## Required tests

The build-logic TestKit test above. The existing `./gradlew test` stays green.

## Commands to run

Iterate with targeted tasks. Run each of these once at the end:
- `cd android && ./gradlew test`
- `cd android && ./gradlew lint detekt ktlintCheck animalsnifferMain` (or the new command)
- `cd android && ./gradlew assembleLegacyDebug assembleModernDebug`
- the style gate: `python3 tools/style-gate/style_gate.py check --changed --scope=android`

## Notes from the orchestrator

- Token budget rules apply (`docs/plan/STATUS.md`). Report in under 80 lines: what changed, the TestKit proof, the gate run time before and after, findings fixed, commands with results, the proposed CLAUDE.md command line, and CHANGED PATHS. CHANGED PATHS must match `git status --porcelain -- android/`, with no `??` files left in scope.
- Do not commit.

## Outcome (filled by the orchestrator after the commit)
