---
name: wdt-promote
description: Open the promotion pull request that brings verified and reviewed work from v2.0.0-AI-agents into main, after the owner has passed a checkpoint. Only the owner merges it. Run it yourself with /wdt-promote.
disable-model-invocation: true
---

Prepare promotion $ARGUMENTS (P1 to P3 in `docs/plan/MASTER_PLAN.md`). If no number is given, use the promotion that follows the latest passed checkpoint. This skill opens a pull request. It never merges, approves or closes one.

1. Check the preconditions. If one fails, list what is missing and stop:
   - The latest round in `docs/plan/checkpoints/H<n>.md` says `Result: PASSED`, written by the owner.
   - `git status --porcelain` is empty and `git status -sb` shows HEAD in sync with `origin/v2.0.0-AI-agents`.
   - HEAD is the SHA under test in that round, or every commit after it is documentation only (`git diff --stat <sha> HEAD` touches only `docs/`).
   - The latest CI run for HEAD on `v2.0.0-AI-agents` is green.
   - Every commit in `git log --oneline origin/main..HEAD` is either a work package commit with a matching `docs/plan/reviews/WP-<id>.md` file, or a brief, status, checkpoint, promotion or `docs:` commit. List any other commit.
   - `python3 tools/style-gate/style_gate.py check --all --no-naming` reports no problems.
   - No promotion pull request is open yet: `gh pr list --base main --head v2.0.0-AI-agents --state open`.
2. Write `docs/plan/promotions/P<n>.md`: the checkpoint and the date it passed, the SHA under test, the work packages included with commit SHA and review file, the CI run link, the reliability SLO table, known limitations, and decisions that were taken by default since the last promotion.
3. Commit and push it: `git add -- docs/plan/promotions/P<n>.md`, `git commit -m "Promotion P<n>: prepared" -- docs/plan/promotions/P<n>.md`, `git push origin v2.0.0-AI-agents`.
4. Open the pull request: `gh pr create --base main --head v2.0.0-AI-agents --title "Promote P<n>: <milestone>" --body-file docs/plan/promotions/P<n>.md`.
5. Tell the owner in eight lines or fewer: the pull request link, what it contains, that CI must be green on it, and that it should be merged with "Create a merge commit" (not squash), so the next promotion compares cleanly. The promotion freeze ends when the owner merges it.
