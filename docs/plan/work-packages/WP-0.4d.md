# WP-0.4d: IPC contract guard per D-49

- Owner agent: wdt-rust-engineer
- Lane: B desktop
- Path scope: `desktop/crates/wdt-ipc-contract/`, plus `desktop/frontend/src/app/bridge/generated/ipc-contract.ts` only if the export changes
- Tags: none
- Depends on: WP-0.4a (3f92488), WP-0.4b (f17d721), D-49 (493ece0)
- Size estimate: S

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. The engineer does not commit. The orchestrator commits after the reviews.

## Goal

The `wdt-ipc-contract` tests enforce the rules D-49 adds to D-43. Optional fields are generated as `field?: T | null` and nothing else. The style gate never sees the generated file, so every generated name must come straight from a Rust source name.

## Scope

- Extend the comment-guard test, or add a sibling test over the generated TypeScript, so it fails when a property has a `T | null` type but is not marked optional (`name: T | null` without `?`).
- Add a test that fails when any type in `wdt-ipc-contract` uses a per-field serde `rename` attribute. Container-level `rename_all` and `rename_all_fields` stay allowed.
  - Choose the simplest reliable mechanism, for example scanning the crate's source files in a test.
  - The test's failure message names the file and the field.
- Show each new test failing on a deliberate violation: a non-optional `Option` field exported as `T | null`, and a `#[serde(rename = "...")]` on a field. Then revert both.

## Out of scope

- Other crates, the frontend code, and any change of the contract types themselves beyond what the demonstration needs (reverted).
- Comments of any kind.

## Inputs to read

- `docs/style/CODING_STYLE.md`
- `docs/architecture/DECISIONS.md` D-43 and D-49
- `docs/architecture/CROSS_LANGUAGE_NETWORKING.md` section 3
- `desktop/crates/wdt-ipc-contract/` and `docs/research/binding-generator.md`

## Acceptance criteria

1. `cd desktop && cargo test --workspace && cargo clippy --workspace --all-targets -- -D warnings && cargo fmt --all --check` passes.
2. The report shows both new tests failing on their deliberate violation, and passing after the revert.
3. `ipc-contract.ts` is byte-identical to the committed file, or regenerated and explained.
4. The style gate passes for `desktop/crates/wdt-ipc-contract` (pip is missing on the host: `PYTHONPATH=/tmp/claude-1001/s/486527174779/scratchpad/pydeps`).

## Required tests

- The two guard tests above. Reliability: none.

## Commands to run

- `cd desktop && cargo test --workspace && cargo clippy --workspace --all-targets -- -D warnings && cargo fmt --all --check`
- `python3 tools/style-gate/style_gate.py check --changed --scope=desktop/crates/wdt-ipc-contract`

## Notes from the orchestrator

- Lesson from WP-0.4b: a test that proves a rule must be shown failing on a violation.
- The Android engineer works in `android/` in parallel. Register new files by path with intent-to-add.

---

## Outcome (filled by the orchestrator after the commit)

- Commit SHA: 3ed35c0
- CI run: none (no workflows before WP-0.5)
- Review rounds: 2
- Follow-ups created: D-49 amendment for the architect; scope widened to the workspace Cargo.toml and Cargo.lock for the syn and proc-macro2 dev-dependencies
