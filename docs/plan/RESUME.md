# Resuming after a lost session

Audience: a fresh orchestrator session that has no memory of earlier sessions, for example after a crash, a usage limit, a closed terminal or a new machine. Everything needed to continue lives in git. Nothing depends on the old conversation or on subagent IDs, which do not survive a session.

## What is saved where

| Knowledge | File | Written when |
|---|---|---|
| Where we stopped and the very next action | `STATUS.md`, section "Resume point" | Rewritten by the orchestrator after every delegation, report, review verdict and commit |
| State of every work package | `STATUS.md`, table | After every commit |
| What a work package must do | `work-packages/WP-<id>.md` | Before delegation, committed |
| Engineer report summaries and every review round with its findings | `reviews/WP-<id>.md` | After each report and each verdict, committed as `WP-<id>: review round <n>` |
| Uncommitted work in progress | the working tree, inside the WP's path scope | By the engineer; never stashed or discarded |
| Decisions and open owner questions | `docs/architecture/DECISIONS.md`, `DECISIONS_NEEDED.md` | When made or asked |
| Follow-ups not yet briefed | `STATUS.md`, section "Follow-ups" | When found |
| Lessons | `docs/knowledge/LESSONS_LEARNED.md` | When a mistake costs a review round |

## Procedure for the fresh session

1. Do the session start steps from the orchestrator instructions: read `CLAUDE.md`, `MASTER_PLAN.md`, `STATUS.md`, `DECISIONS_NEEDED.md`; check the branch, `git status`, the CLI login.
2. Read `STATUS.md` "Resume point". Each line names a WP or follow-up, its agent type, its stage, its uncommitted paths and its next action.
3. Compare `git status --porcelain` with the uncommitted paths listed there. Paths that belong to no line: stop and ask the owner. Never discard them.
4. Continue each line according to its stage:

| Stage | What to do |
|---|---|
| `implementing` | Start a new agent of the named type. Give it the brief path, the path scope and this sentence: "Work from an earlier session already exists uncommitted in your scope. Read `git status` and `git diff` for your scope first, then continue the brief from that state. Do not discard any of it." |
| `fixing round <n>` | Start a new engineer agent as above and give it the findings of round `<n>` from `reviews/WP-<id>.md` verbatim. |
| `review round <n>` | Start new reviewer agents with the brief, the scope and the engineer report summary from `reviews/WP-<id>.md`. |
| `approved, not committed` | Commit as in the orchestration loop, step 10. |
| `committed, CI pending` | Check the run for that commit and continue with step 11. |
| `docs task` | Start the named docs agent again with the task text recorded on the line. |

5. After every step, rewrite "Resume point" before doing anything else, and commit it with the other plan files in the next commit.

## Rules that keep this working

- The orchestrator never keeps state only in the conversation. A finding, a direction given to an engineer, or a choice between options goes into `reviews/WP-<id>.md` or `STATUS.md` before or together with the message that acts on it.
- Commit `reviews/WP-<id>.md` after each round, even while the WP's code is uncommitted. The review file is in `docs/plan/` and never mixes with code paths.
- Briefs stay self-contained: a new agent must be able to finish the WP from the brief plus the working tree.
