---
name: wdt-status
description: Show a short status report of the WDT build - phase, committed and in-progress work packages, uncommitted paths per lane, CI state, promotion freeze, blockers and decisions waiting for the user.
disable-model-invocation: true
---

Produce a status report of at most twenty lines:

1. Read `docs/plan/STATUS.md` and `docs/plan/DECISIONS_NEEDED.md`.
2. Run `git branch --show-current`, `git status --short`, `git log --oneline -10`, `gh run list --branch v2.0.0-AI-agents --limit 3` and `gh pr list --base main --head v2.0.0-AI-agents --state all --limit 1`.
3. Report: current phase and milestone, work packages committed since the last checkpoint, work in progress with lane and owner agent, uncommitted paths grouped by lane, CI state of the latest push, promotion freeze and the promotion pull request if any, blockers, decisions waiting for the user (each with its default), and the next checkpoint with what it needs.

Do not change any files.
