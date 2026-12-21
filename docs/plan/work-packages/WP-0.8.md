# WP-0.8: Style gate fails closed without its parser, and counts only checked files (was FU-39)

- Owner agent: wdt-devops-engineer
- Lane: E exclusive
- Path scope: `tools/style-gate/` only (`style_gate.py`, `README.md`, a new `tests/` folder). `configuration.json` only if a test needs no change there; do not change its rules or exclusions.
- Tags: none
- Depends on: WP-0.5a (style gate in CI), committed
- Size estimate: S (under 300 changed lines)

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the reviews. Lanes A and B are idle while this WP runs.

## Goal

The style gate must never pass silently when it could not check. Today, without `tree_sitter` installed, `check` crashes with a traceback (exit 1) instead of exiting 3 with the install message, and the post-tool-use hook treats exit 1 as a non-blocking hook error, so edits pass unchecked. The "N files checked" count also includes excluded files, so a fully excluded scope reports "59 files checked, no problems found".

## Scope

1. `style_gate.py:157`: `parse_source` imports `tree_sitter` before the guarded imports in `load_tree_sitter_language`. Move every parser import behind the same guard so a missing parser raises `MissingStyleGateDependencies` in every mode.
2. Exit behaviour per mode when dependencies are missing:
   - `check`: exit 3 with the install message (as designed).
   - `post-tool-use`: must block the edit in the way Claude Code hooks block (exit code 2 with the message on standard error), not exit 1. Read the existing hook handling in `style_gate.py` and the hook protocol it already uses; keep it consistent.
   - `subagent-stop`: currently returns 0 on purpose (lines about 500-501). Keep that, but print a clear warning on standard error that nothing was checked. Say in the README why it stays 0.
3. `style_gate.py:477`: report files checked and files skipped by exclusion separately, for example "0 files checked, 59 skipped by exclusions, no problems found". When every file in scope was excluded, say so in plain words.
4. Tests with Python `unittest` in `tools/style-gate/tests/` (no new dependency): simulate a missing `tree_sitter` (for example by putting a blocker into `sys.modules` or `importlib` hooks in the test, not by uninstalling), and assert the exit code and message of `check`, `post-tool-use` and `subagent-stop`; assert the checked and skipped counts for a scope that is fully excluded and one that is partly excluded; one positive test that a real comment in a temporary `.rs` file is still found when the parser is present (skip that one only if `tree_sitter` is missing, and print that it was skipped; CI installs it).
5. `tools/style-gate/README.md`: the exit codes per mode and the new output line. Also add the documented way to check spike code for real (a scratch copy of the configuration without `spikes/**`), since three spikes needed it.
6. If `.github/workflows/style-gate.yml` should run the new tests, report the exact step to add under SHARED FILE CHANGES PROPOSED; you may edit `.github/workflows/style-gate.yml` yourself (lane E) to add one step that runs `python -m unittest discover -s tools/style-gate/tests` (corrected after the WP: `-t .` fails on the hyphen) after the requirements install.

## Out of scope

- Any change to the gate's rules, allowed acronyms or exclusions; the branch guard (`tools/branch-guard/`, owner-only) and `.claude/` (owner-only). If a fix needs a change in the hook registration under `.claude/`, do not make it: describe it in the report.

## Inputs to read

- `docs/style/CODING_STYLE.md` sections on naming and comments (the gate itself follows the code rules: no comments, full names)
- `tools/style-gate/style_gate.py`, `tools/style-gate/README.md`, `.github/workflows/style-gate.yml`
- `docs/plan/reviews/WP-0.S6.md`, section "wdt-code-reviewer, round 4", pre-existing findings
- `docs/knowledge/LESSONS_LEARNED.md` lines about the style gate and pip on this host

## Acceptance criteria

1. With `tree_sitter` unavailable, `check` exits 3 with the install message and `post-tool-use` blocks (exit 2, message on standard error); no traceback.
2. `subagent-stop` still exits 0 and warns that nothing was checked.
3. The summary line separates checked from excluded files; a fully excluded scope does not claim any file was checked.
4. The new tests pass with and without the parser installed; the existing gate run `python3 tools/style-gate/style_gate.py check --all` (with the pinned requirements in the scratchpad) still passes on the repository.

## Required tests

- `tools/style-gate/tests/` as in scope item 4. Reliability: none.

## Commands to run

- Install `tools/style-gate/requirements.txt` into the scratchpad (this host has no pip system-wide; see LESSONS_LEARNED.md) and set `PYTHONPATH`.
- `python3 -B -m unittest discover -s tools/style-gate/tests` (corrected after the WP) with and without `PYTHONPATH` pointing at the parser.
- `python3 tools/style-gate/style_gate.py check --all` with the parser.
- `python3 tools/style-gate/style_gate.py check --changed --scope=tools/style-gate`

## Notes from the orchestrator

- Report under 60 lines: commands with results, CHANGED PATHS, NEW DEPENDENCIES (expected none), SHARED FILE CHANGES PROPOSED (for example the CLAUDE.md style gate row, or a `.claude/` hook change the owner must make). Mark new files with `git add -N` so none stays `??`.

---

## Outcome (filled by the orchestrator after the commit)

- Commit SHA:
- CI run:
- Review rounds:
- Follow-ups created:
