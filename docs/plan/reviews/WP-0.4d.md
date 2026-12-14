# Reviews: WP-0.4d IPC contract guard per D-49

## Engineer report summary (wdt-rust-engineer, 2026-12-14)

- `tests/nullable_property_guard.rs`: hand-written scanner over the generated TypeScript; fails on a `T | null` property without `?`. Five synthetic tests, plus runs over the committed file and a fresh export. Demonstrated with an `f64` field (`ratio: number | null`): 2 failures, then green after revert. An `Option` field cannot trigger it: specta-serde 0.0.16 exports every `Option` as `field?: T | null` whatever its serde attributes.
- `tests/rename_attribute_guard.rs`: fails on any serde or specta `rename` in the crate's sources (field or container level; `rename_all` and `rename_all_fields` allowed), with file, line and item. Demonstrated with `#[serde(rename = "peer")]`.
- `tests/optional_field_guard.rs` (added on the orchestrator's request): every `Option<...>` field, including in enum struct variants, must carry `default` and `skip_serializing_if = "Option::is_none"`; the only automatic enforcement of D-49 "omitted, never null". Demonstrated by dropping `skip_serializing_if` from `display_title`. Tuple variants are skipped.
- Shared helpers in `tests/support/` (`source_scanning.rs`, `word_matching.rs`); `word_matching.rs` carries `#![allow(dead_code)]` because not every test file uses both functions.
- `src/` and `ipc-contract.ts` byte-identical to HEAD. Workspace: 78 tests pass, clippy, fmt and style gate clean.
- Proposed: D-49 wording (Option always exports as `?: T | null`; required `T | null` only from f32/f64 or overrides; any rename banned; `optional_field_guard.rs` enforces omission) for the architect; a lesson line.

## wdt-code-reviewer, round 1

Pending.
