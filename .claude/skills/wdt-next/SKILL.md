---
name: wdt-next
description: Run exactly one WDT work package through the full loop (brief, implementation, reviews, commit, push, CI, status update), then stop and report. Use when you want step-by-step control instead of the continuous orchestration loop.
disable-model-invocation: true
---

Run one work package, then stop.

1. Do the session checks from `.claude/agents/wdt-orchestrator.md` ("Before anything else in a session").
2. If $ARGUMENTS names a work package (for example `WP-1.2`), use it. Otherwise pick the next ready work package from `docs/plan/STATUS.md`. Respect the promotion freeze.
3. Follow the orchestration loop in `.claude/agents/wdt-orchestrator.md`, steps 2 to 12, for this single work package.
4. Stop after the CI result and the STATUS.md update, or earlier if a reviewer blocks three times or a decision is needed.
5. Report in ten lines or fewer: what was committed (SHA), review rounds needed, CI result, follow-ups created, and the next ready work package.
