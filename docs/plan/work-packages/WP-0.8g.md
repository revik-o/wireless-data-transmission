# WP-0.8g: Kotlin package rename to the module-derived names (D-53)

- Owner agent: wdt-android-engineer
- Lane: A android
- Path scope: `android/` (and `tools/design-tokens/` only if its generated Kotlin carries the old package; then report it, because that part is lane E)
- Tags: none
- Depends on: Phase 0 exit (drift check finding 2, Q-60 default), committed
- Size estimate: S (mechanical moves and import changes)

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the review.

## Goal

D-53 says each module's package is `com.revik.wdt.<module>`, with hyphens dropped. Three modules break that rule:

| Module | Package today | Package after this WP |
|---|---|---|
| `ui-modern` | `com.revik.wdt.modern` | `com.revik.wdt.uimodern` |
| `ui-legacy` | `com.revik.wdt.legacy` | `com.revik.wdt.uilegacy` |
| `core/interop-tests` | `com.revik.wdt.interop` | `com.revik.wdt.interoptests` |

Rename them now, while no APK is public. The application ID `com.revik_o.wdt` does not change.

## Scope

- Move the source directories (main, test and androidTest source sets) with `git mv`.
- Update every package declaration and import, the `namespace` values in `build.gradle.kts`, and every reference in XML (layouts, manifests, themes and `tools:context`), ProGuard and multidex keep files, and test runner arguments.
- `tools/design-tokens` generates `WdtDesignTokens.kt` and `WdtIcons.kt` with a package name.
  - If that package is `com.revik.wdt.modern.designsystem`, the generator must change too. That is lane E; report it as SHARED FILE CHANGES PROPOSED with the exact change.
  - Hand-editing the generated file breaks the staleness check, so do not do that. Stop after the Android part, and the orchestrator schedules the generator change in the same commit.

## Acceptance criteria

1. `grep -rn "com\.revik\.wdt\.\(modern\|legacy\|interop\)\b" android --include=*.kt --include=*.kts --include=*.xml --include=*.pro` finds nothing outside `build/`.
2. `cd android && ./gradlew assembleLegacyDebug assembleModernDebug test lint detektMain detektTest ktlintCheck animalsnifferMain` passes.
3. The instrumented test APKs build (`assembleLegacyDebugAndroidTest assembleModernDebugAndroidTest`). Running them is not required: the CI emulator run covers it.
4. The style gate is clean on `android`.

## Notes from the orchestrator

- Report under 15 lines: CHANGED PATHS (git mv counts), commands with results, and the generator change if one is needed.
