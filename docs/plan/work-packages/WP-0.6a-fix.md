# WP-0.6a-fix: Frontend unit tests leak a loaded locale between spec files

- Owner agent: wdt-devops-engineer (lane E, the author of WP-0.6a)
- Lane: E exclusive
- Path scope: `desktop/frontend/src/**/*.spec.ts` and the test setup under `desktop/frontend/src/testing/` or the Vitest configuration
- Tags: none
- Depends on: WP-0.6a (6569474, 6adc0c1), committed
- Size estimate: S

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the review.

## Goal

CI run 50921143764 (Desktop Linux, commit 6adc0c1) was red in "Frontend lint, unit and end-to-end tests", step "Unit tests". In `src/app/placeholder/placeholder-screen.spec.ts`, 2 of 5 tests failed:
- expected 'No transfer yet', received 'Передач пока нет';
- expected 'Completed', received 'Завершено'.

Desktop Windows on the same commit and the local runs passed, 168 of 168. A spec file evidently loads the Russian or Ukrainian translations into the global `$localize` state and never resets them, so the result depends on the order in which files share a worker. WP-0.6a added `token-literals.spec.ts`, `index-html.spec.ts` changes and `end-to-end/bundled-fonts.spec.ts`; check those first, then every spec that calls `loadTranslations` or switches locale.

After this WP, every spec that changes the locale restores it, or the global setup resets it before each test, and the suite passes in any order.

## Acceptance criteria

1. Reproduce the failure locally by forcing the order: run the leaking spec and `placeholder-screen.spec.ts` in one worker with no isolation, or use `vitest --sequence.shuffle` with a fixed seed. Report the command and the seed.
2. Fix the leak at its source (clear the translations after the test, `clearTranslations()` or the project's equivalent). Do not pin the file order, and do not add retries.
3. The suite passes with shuffle on several seeds, with `npm run lint`, `npm test` and `npm run e2e` all passing, and a clean style gate.
4. If the cause is in code older than WP-0.6a, say so.

## Notes from the orchestrator

- A flaky test is a bug (CLAUDE.md). Keep the seed. Report under 20 lines.
