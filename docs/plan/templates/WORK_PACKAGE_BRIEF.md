# WP-<id>: <title>

- Owner agent: <wdt-...-engineer>
- Lane: <A android | B desktop | E exclusive>
- Path scope: <folders and files this WP may change; must sit inside the owner agent's lane in tools/agent-lanes.json>
- Tags: <security, ui, protocol, reliability, or none>
- Depends on: <committed WPs>
- Size estimate: <S under 300 lines, M under 800, L under 1,500 changed lines>

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. The engineer does not commit. The orchestrator commits after the reviews.

## Goal

<Two or three sentences: what exists after this WP that did not exist before.>

## Scope

- <Modules, crates, folders and files to create or change>

## Out of scope

- <What not to touch, including tempting refactors and anything outside the path scope>

## Inputs to read

- `docs/style/CODING_STYLE.md` (always)
- <spec sections, decisions, feature specs, research files>
- <reference images with sizes, for ui work>

## Acceptance criteria

1. <Observable behavior, proven by a named test or a command output>
2. <...>

## Required tests

- <unit, integration, interop, emulator, screenshot, e2e>
- <reliability: simulation seeds, fault scenarios by id from TRANSFER_RELIABILITY.md, or "none">

## Commands to run

- <exact commands from CLAUDE.md for the touched areas>
- `python3 tools/style-gate/style_gate.py check --changed --scope=<path scope>`

## Notes from the orchestrator

- <known pitfalls, related lessons from LESSONS_LEARNED.md>

---

## Outcome (filled by the orchestrator after the commit)

- Commit SHA:
- CI run:
- Review rounds:
- Follow-ups created:
