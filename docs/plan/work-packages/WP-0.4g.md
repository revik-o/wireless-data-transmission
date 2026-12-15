# WP-0.4g: Frontend startup test cleanup after WP-0.4f (was FU-32), Copilot trial

- Lane: B, desktop frontend
- Agent: GitHub Copilot CLI (`copilot -p`), the first Copilot trial of an outside code agent (Q-40); review by wdt-code-reviewer as usual
- Path scope, and the only files you may change:
  - `desktop/frontend/end-to-end/startup-handover.spec.ts`
  - `desktop/frontend/src/app/startup/startup-reporter.spec.ts`
- Tags: test
- Depends on: WP-0.4f (committed a969a48)

## Hard rules (the project's CLAUDE.md, shortened for this task)

1. Never run git commands. The orchestrator commits.
2. Change only the two files listed above.
3. No comments in source code of any kind.
4. Full, unabbreviated names for everything you declare. Never use one-letter names, including in arrow-function parameters.
5. Do not disable, skip or weaken any test or lint rule, and do not install or update packages.

## Goal

Tidy up three test points that the WP-0.4f code review left open.

## Tasks

1. In `end-to-end/startup-handover.spec.ts`, the test "a failed bootstrap" (around line 157) uses `page.waitForTimeout(500)` to show that no second failure report arrives. The Vitest tests already prove "first failure only", so remove the fixed wait and the second-count assertion. Keep the assertions that `report_frontend_startup_failure` is recorded exactly once, and that `applicationBootstrapped` and `translationsLoaded` are never recorded. Wait for the first report with Playwright's polling (`expect.poll` or a locator or event wait), not a timeout.
2. In the same test (around lines 160 to 168), the chunk to abort is found by searching each response body for `src/locale/messages.uk.json`, which depends on how the development build is split into chunks. Make the selection less fragile, for example by also matching the request URL pattern Angular uses for lazy locale chunks. If no robust option exists, keep the current matcher and make its failure message say clearly that no locale chunk was found, so a chunking change points at the matcher.
3. In `src/app/startup/startup-reporter.spec.ts` (around line 49), rename the test "reports a failure before the main interface is interactive" to say "before the application is bootstrapped", which is the current rule.

## Commands to run (from `desktop/frontend/`)

- `npm test`
- `npm run lint`
- `npm run e2e`

All three must pass.

## Report

Write a final message of at most 25 lines:
- what you changed;
- each command with its result;
- the list of changed files.

## Outcome (filled by the orchestrator after the commit)
