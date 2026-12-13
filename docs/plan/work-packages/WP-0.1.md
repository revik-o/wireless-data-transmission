# WP-0.1: Repository restructure

- Owner agent: wdt-devops-engineer
- Lane: E exclusive (lanes A and B are idle while this runs)
- Path scope: `Android/` (delete), `Windows/` (delete), `README.md`, `LICENSE`, `NOTICE`, `android/README.md`, `desktop/README.md`, `spikes/README.md`, `.gitignore`
- Tags: none
- Depends on: none
- Size estimate: S in new lines (the deletion of `Android/` and `Windows/`, 225 tracked files, is mechanical)

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. The engineer does not commit. The orchestrator commits after the reviews.

## Goal

The v2 branch holds only the new monorepo layout: the old v1 and v2-dev code in `Android/` and `Windows/` is gone (it stays in git history and under tag `WDT-v2.0.0-dev`), the top-level folders of ARCHITECTURE.md exist, and the root README, LICENSE and NOTICE describe the v2 project.

## Scope

- Delete `Android/` and `Windows/` with `git rm -r -q -- Android Windows` (staging the deletion is allowed for this WP only, because git tracks deletions through the index; do not commit).
- Create placeholder `android/README.md`, `desktop/README.md` and `spikes/README.md`, each a few lines: what the folder will hold (from `docs/architecture/ARCHITECTURE.md` sections 2 and 3, and MASTER_PLAN.md Phase 0 for `spikes/`), and which work package creates its contents (WP-0.3 for `android/`, WP-0.4 for `desktop/`). `spikes/README.md` states that spike code is excluded from the style gate and deleted or rewritten after its decision.
- Rewrite the root `README.md` for v2: project name "WDT — Wireless Data Transmission" (the owner wants the full name shown, Q-02), the pitch from CLAUDE.md (AirDrop-style, no accounts, no cloud, end-to-end encrypted), the platform list (Android 4.4 / API 19 to Android 17 / API 37, phones and tablets; Windows 10 and 11; Linux X11 and Wayland), a status line saying v2.0.0 is in development, links to `docs/` entry points (ARCHITECTURE.md, PROTOCOL.md, MASTER_PLAN.md, CODING_STYLE.md, TRANSFER_RELIABILITY.md), and a License section naming Apache-2.0. No image links into `Android/` (the old logo path disappears). No percent-complete tables.
- Add `LICENSE` with the full, unmodified Apache License 2.0 text (owner answered Q-01: Apache-2.0). Add `NOTICE` with the project name, `Copyright 2021-2026 The WDT authors` and one line that the product includes software developed by third parties under their own licenses, listed in `docs/research/VERSION_BASELINE.md`.
- `.gitignore`: only if a pattern still refers to removed folders; otherwise leave it unchanged.

## Out of scope

- Anything under `docs/`, `CLAUDE.md`, `HOW_TO_START.md`, `design/`, `app-refs/`, `tools/`, `.claude/`, `.github/`. Report needed changes in SHARED FILE CHANGES PROPOSED instead (for example the references to `Android/` and `Windows/` in docs).
- Creating Gradle or Cargo projects (WP-0.3, WP-0.4).
- Creating, listing or checking tags or branches (the branch guard blocks tag commands). The tag `WDT-v2.0.0-dev` belongs to the owner; the orchestrator confirms it with the owner.

## Inputs to read

- `docs/style/CODING_STYLE.md`
- `docs/architecture/ARCHITECTURE.md` sections 1 to 3
- `CLAUDE.md` (pitch, repository map)
- `docs/plan/DECISIONS_NEEDED.md` Q-01, Q-02, Q-05

## Acceptance criteria

1. `git ls-files Android Windows` prints nothing; `ls` shows no `Android/` or `Windows/` folder.
2. The tree contains `android/`, `desktop/`, `design/`, `docs/`, `tools/`, `spikes/`, `app-refs/`, `.claude/`, `README.md`, `LICENSE`, `NOTICE`, `CLAUDE.md`, `HOW_TO_START.md`.
3. `LICENSE` is byte-identical to the Apache-2.0 text published at apache.org (report the checksum and source).
4. `python3 tools/style-gate/style_gate.py check --all` passes.
5. No file outside the path scope is changed: `git status --porcelain` shows only paths from the scope.

## Required tests

- No code; the style gate run and the tree checks above are the tests.
- Reliability: none.

## Commands to run

- `git ls-files Android Windows | wc -l`
- `git status --porcelain`
- `python3 tools/style-gate/style_gate.py check --all`

## Notes from the orchestrator

- The owner answered Q-05 "Yes": removal is approved.
- Git history keeps the removed folders whether or not the tag exists, so the removal is reversible.

---

## Outcome (filled by the orchestrator after the commit)

- Commit SHA: e44a4ab
- CI run: none (no workflows before WP-0.5)
- Review rounds: 1 (APPROVE, four nits applied)
- Follow-ups created: none
