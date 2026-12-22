# WP-0.8d: Design token colors generated once into :design-resources

- Owner agent: wdt-devops-engineer
- Lane: E exclusive
- Path scope: `tools/design-tokens/`, `android/design-resources/`, `android/ui-modern/`, `android/ui-legacy/` (generated colors and their uses), `.github/workflows/design-tokens.yml`
- Tags: none
- Depends on: WP-0.8g, WP-0.8e, committed
- Size estimate: S

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the review.

## Goal

Whole-phase review finding D6: `design_tokens_colors.xml` is generated twice, with identical content, into `android/ui-modern/src/main/res/values` and `android/ui-legacy/src/main/res/values` (`tools/design-tokens/src/output-targets.mjs:22-30`). Generate it once into `:design-resources`, which already holds the fonts and icons and is an `api` dependency of both UI modules.

## Scope

- One output target for the color resources in `android/design-resources/src/main/res/values/`. Remove both copies.
- Check every use in ui-modern and ui-legacy (themes, layouts, Kotlin `R.color` references) still resolves.
  - An `R.color` reference in a module whose namespace no longer owns the color needs the `com.revik.wdt.designresources.R` import (or a non-transitive R setting check).
  - Report how you resolved it.
- The `tools:keep` rule moves with the file. Lint must stay clean with no wider keep.
- Update the workflow path filters, the generator README and the tests (byte-for-byte regeneration, the workflow-paths test).

## Acceptance criteria

1. `cd tools/design-tokens && npm ci --ignore-scripts && npm run generate && npm test` passes. No stale file is left at the old paths.
2. `cd android && ./gradlew assembleLegacyDebug assembleModernDebug test lint detektMain detektTest ktlintCheck animalsnifferMain` passes.
3. actionlint is clean, and the style gate is clean on the touched paths.

## Notes from the orchestrator

- Report under 12 lines: CHANGED PATHS, commands with results.
