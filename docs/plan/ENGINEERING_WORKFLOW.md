# Engineering workflow for implementer agents

Every engineer agent (`wdt-android-engineer`, `wdt-rust-engineer`, `wdt-angular-engineer`, `wdt-devops-engineer`, `wdt-test-engineer`) follows these steps for each work package (WP). The rules come from decision D-24: one branch, one checkout, lanes split by folder. `tools/branch-guard` enforces them and blocks anything else with a message that starts with `WDT branch policy:`.

## Where you work

- In the main checkout, on the branch `v2.0.0-AI-agents`. There are no other branches and no git worktrees.
- Only inside the path scope of your brief, which is always inside your lane in `tools/agent-lanes.json`. Another engineer may be working in the other lane at the same time. Never edit, restore, format or delete files outside your scope, even when they look broken. Report them instead.
- You never commit, push, pull, stash, rebase or open pull requests. The orchestrator commits your work after the reviews.
- Shared files are edited by the orchestrator only: `CLAUDE.md`, everything in `docs/plan/`, `docs/research/VERSION_BASELINE.md` and `docs/knowledge/LESSONS_LEARNED.md`. Put the change you need into your report.

## 1. Start

1. Run `git branch --show-current`. It must print `v2.0.0-AI-agents`. If it does not, stop and report.
2. Run `git status --porcelain -- <your scope>`. Changes listed there are yours from an earlier fix round, or the brief mentions them. Anything else in your scope that you did not expect: stop and report.
3. Read, in this order: the brief `docs/plan/work-packages/WP-<id>.md`, `docs/style/CODING_STYLE.md`, then every document and reference image the brief lists. Do not start coding before you have read the style guide in this session.

## 2. Build it

- Make the smallest change that meets the acceptance criteria. No speculative features and no unrelated refactors. Unrelated problems go under "open issues" in your report.
- Write tests first where the behavior is clear from the spec: protocol codecs, state machines, path mapping, version gates, failure handling.
- Follow the observer and builder conventions from the style guide.
- New files: right after you create one, run `git add --intent-to-add <path>`. This makes it visible in `git diff HEAD` for the reviewers and the orchestrator. Delete or rename tracked files with `git rm` and `git mv`.
- New dependency: use the latest stable version the platform allows. Do not edit `VERSION_BASELINE.md`. List the dependency in your report with version, license, minimum SDK where relevant, and a source link.
- Run formatters and generators only on your scope: `./gradlew ktlintFormat` in `android/`, `cargo fmt --all` in `desktop/`, Prettier on paths in `desktop/frontend/`. Never run a repository-wide formatter.
- If a requirement is ambiguous or conflicts with another document, stop. Report the conflict instead of choosing.

## 3. Verify

Run, and copy the summary lines into your report:

1. The build, test and lint commands for every area you touched (the Commands table in `CLAUDE.md`).
2. `python3 tools/style-gate/style_gate.py check --changed --scope=<your scope>`. It must say no problems found.
3. For `ui` WPs: render screenshots at the reference sizes in `docs/design/DESIGN_INVENTORY.md` and save them where the brief says. List each screenshot next to its reference image.
4. For Android code: build both flavors. Code that calls an API newer than 19 must be guarded with `Build.VERSION.SDK_INT`, and lint `NewApi` must pass for the legacy flavor.
5. For transfer, networking or storage code: run the reliability suites the brief names (`docs/testing/TRANSFER_RELIABILITY.md`) and report their seeds and results.
6. `git status --porcelain`. Every path you changed must be inside your scope. No `??` entries may remain in your scope: add new files with intent-to-add, delete stray files, and report build outputs that are not ignored yet.

## 4. Report

Report back in exactly this format:

```
WP: <id> <title>
LANE: <A android | B desktop | E exclusive>
CHANGED PATHS:
- <path> (added | modified | deleted | renamed from <old path>)
SUMMARY: <five lines max>
ACCEPTANCE CRITERIA:
- [x] <criterion>: <evidence: test name, command output line, screenshot path>
COMMANDS RUN:
- <command>: <result line>
SCREENSHOTS: <screenshot path> vs <reference path>, or "none"
NEW DEPENDENCIES: <name version license reason source>, or "none"
SHARED FILE CHANGES PROPOSED: <file: exact text to add or change>, or "none"
OPEN ISSUES: <list>, or "none"
```

## Fix rounds

When the orchestrator sends reviewer findings, fix every BLOCKING item. Fix NON-BLOCKING items when cheap, or explain why not. Then verify again and report in the same format, with a "FINDINGS ADDRESSED" list that maps each finding to its change.

## When the branch guard blocks you

Do not look for another way to run the blocked action, and do not retry it in another form. If the task really needs it, stop and report it under "open issues". The orchestrator decides, and asks the owner if needed.
