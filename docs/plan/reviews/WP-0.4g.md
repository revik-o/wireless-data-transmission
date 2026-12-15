# WP-0.4g reviews

## Engineer report: Copilot trial (Q-40), 2026-12-15

GitHub Copilot CLI 1.0.127 ran once with `copilot -p`, default model. It could write only to the two briefed files (path rules), run only `npm run` and `npm test`, and every `git` command was denied. It took 1 minute 15 seconds and 0.82 AI credits.

The change (+7 −6 lines):
- the fixed `waitForTimeout` and the duplicate report count are removed from the failed-bootstrap e2e test;
- the locale-chunk matcher gets a clear failure message;
- the reporter test is renamed to "bootstrapped".

Copilot ran `npm test`, `npm run lint` and `npm run e2e` itself, and all passed. HEAD, the branches and the stash list are unchanged, and only the two files changed.

Orchestrator's rerun: `npm test` passes, `npm run lint` passes, `npm run e2e` passes 24 of 24, and the style gate is clean on both files.

## wdt-code-reviewer, round 1

Verdict: REQUEST_CHANGES

Blocking:
- `startup-handover.spec.ts:174-185`: the new "no locale chunk found" message can never show when the matcher misses. If no chunk matches, nothing is aborted, bootstrap succeeds, and the report poll times out first with a generic error. Fix: before the report poll, add `await expect.poll(() => localeChunkFound, { message: '<same text>' }).toBe(true);`, or give the report poll that message.

Non-blocking:
- Task 1 is met; the Vitest test covers a late second report.
- Angular's esbuild dev chunks are `chunk-<hash>.js`, so keeping the body matcher is right.
- The rename is correct, style is clean, and the scope is the two files.

## Engineer report, Copilot fix run (2026-12-15)

One 25-second Copilot run, with the same restrictions and write access to the e2e spec only: it added the `localeChunkFound` poll with the clear message before the report poll and removed the redundant assertion. Orchestrator's rerun: lint passes, e2e 24 of 24, the style gate is clean, and git is unchanged.

## wdt-code-reviewer, round 2 (confirmation)

Verdict: APPROVE

The matcher miss now fails with the clear message before the report poll; the rest of the test is unchanged. The scope is the two files (+9 −6), and style is clean.
