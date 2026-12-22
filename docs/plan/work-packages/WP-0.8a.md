# WP-0.8a: Phase 0 cleanup, shared Python tool helpers and performance-lab tests in CI

- Owner agent: wdt-devops-engineer
- Lane: E exclusive
- Path scope: `.github/scripts/`, `.github/workflows/`, `tools/performance-lab/`, `tools/transfer-lab/`, a new shared Python package under `tools/` if needed (for example `tools/python-common/`), `docs/testing/` only for command lines that change
- Tags: none
- Depends on: Phase 0 exit
- Size estimate: M (capped at 1,500 changed lines; split if larger)

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the review.

## Goal

This WP fixes findings from the Phase 0 whole-phase review (`docs/plan/reviews/PHASE-0-EXIT.md`, step 2).

## Scope

1. Duplication: `read_trace`, the wait-until loops and the process-stop code are repeated across `.github/scripts`, `tools/performance-lab` and `tools/transfer-lab`.
   - Extract one small module for each responsibility. No `utils` or `helpers` names (CLAUDE.md rule 4).
   - All three tool sets use it.
   - Keep the stdlib-only constraint, and keep each tool runnable with its documented command, with no install step.
2. Platform detection is written twice. Make it one implementation.
3. Six temporary-directory test helpers create directories and never remove them. Make them clean up, with `tempfile.TemporaryDirectory` or `addCleanup`.
4. The performance-lab tests run in no workflow. Run `cd tools/performance-lab && python3 -B -m unittest discover -s tests -t .` in CI.
   - Use the existing workflow that best fits, or a small new one.
   - Path filters must include the shared module and performance-lab.
5. The `desktop-extended.yml` push filter has gaps. Make it cover every path the workflow builds from: crates, src-tauri, frontend, `tools/package-check`, the lock files and its own file.
6. Every workflow that runs a tool using the shared module also triggers on changes to it.

## Out of scope

The composite CI actions and the license and permission consistency test are WP-0.8b.

## Acceptance criteria

1. The unit tests of `tools/transfer-lab`, `tools/performance-lab`, `tools/style-gate` and `.github/scripts` (if it has tests) pass.
2. `python3 tools/transfer-lab/transfer_lab.py selftest` and `python3 tools/transfer-lab/transfer_lab.py run --suite ci` pass locally. These are rootless and use `unshare`. Build `spikes/S3/desktop` first. Do not rerun a failing scenario; report it.
3. No duplicated helper remains. Show it with a grep.
4. actionlint is clean, and the style gate is clean on the touched paths.

## Notes from the orchestrator

- Never use the owner's display. The performance-lab startup run is not needed here.
- Report under 20 lines: CHANGED PATHS, commands with results, the grep proof.
