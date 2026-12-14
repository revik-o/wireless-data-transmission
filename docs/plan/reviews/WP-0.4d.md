# Reviews: WP-0.4d IPC contract guard per D-49

## Engineer report summary (wdt-rust-engineer, 2026-12-14)

- `tests/nullable_property_guard.rs`: hand-written scanner over the generated TypeScript; fails on a `T | null` property without `?`. Five synthetic tests, plus runs over the committed file and a fresh export. Demonstrated with an `f64` field (`ratio: number | null`): 2 failures, then green after revert. An `Option` field cannot trigger it: specta-serde 0.0.16 exports every `Option` as `field?: T | null` whatever its serde attributes.
- `tests/rename_attribute_guard.rs`: fails on any serde or specta `rename` in the crate's sources (field or container level; `rename_all` and `rename_all_fields` allowed), with file, line and item. Demonstrated with `#[serde(rename = "peer")]`.
- `tests/optional_field_guard.rs` (added on the orchestrator's request): every `Option<...>` field, including in enum struct variants, must carry `default` and `skip_serializing_if = "Option::is_none"`; the only automatic enforcement of D-49 "omitted, never null". Demonstrated by dropping `skip_serializing_if` from `display_title`. Tuple variants are skipped.
- Shared helpers in `tests/support/` (`source_scanning.rs`, `word_matching.rs`); `word_matching.rs` carries `#![allow(dead_code)]` because not every test file uses both functions.
- `src/` and `ipc-contract.ts` byte-identical to HEAD. Workspace: 78 tests pass, clippy, fmt and style gate clean.
- Proposed: D-49 wording (Option always exports as `?: T | null`; required `T | null` only from f32/f64 or overrides; any rename banned; `optional_field_guard.rs` enforces omission) for the architect; a lesson line.

## wdt-code-reviewer, round 1

Verdict: REQUEST_CHANGES

Blocking:

1. `tests/optional_field_guard.rs:42` scans only `{ ... }` bodies; an `Option` in a tuple position (newtype struct or tuple variant) is sent as `null` undetected. Reviewer probe: `pub struct DisplayLabel(Option<String>)` used as `display_label` serialized `"displayLabel":null`, exported `export type DisplayLabel = string | null;`, and all three guards passed. Fix: fail on any `Option` in a tuple field of a struct or variant; synthetic tests for both; show it failing on this case. Cheaper TypeScript-side complement: flag a nullable top-level alias (`export type X = ... | null`).

Answers to the orchestrator's questions:

- Mutation checks: field and container `rename`, `rename` with `rename_all`, variant `rename`, missing `skip_serializing_if`, `Option` in an enum struct variant with no or partial attributes, and `f64` in a variant are all caught. Missed: tuple positions (blocking), fully qualified `std::option::Option<...>`, and `#[cfg_attr(..., serde(rename = ...))]`.
- Scanners: correct on today's crate but fragile (keywords inside string literals, generic bounds with `(` taken for tuple bodies, bracket counting unaware of strings, `null` found only at union ends). `syn` 3.0.10 is already in `Cargo.lock` through `bon-macros`; as a dev-dependency with `full` and `visit` it adds no crate and replaces about 200 lines with a short visitor that handles tuple fields, qualified paths (last segment) and attribute meta including `cfg_attr`. Recommended for the two Rust-source guards; keep the TypeScript scanner.
- `#![allow(dead_code)]` in `tests/support/word_matching.rs`: acceptable (each test file is its own crate; `#[expect]` would fail where both functions are used); it disappears with `syn`.
- Style: gate clean, no comments, clean responsibility split.

Non-blocking:

- `OptionalFieldViolation`, `RenameViolation`, `Member` built with struct literals at three or more fields (CLAUDE.md rule 6); two near-identical `describe` functions. Likely gone with the rewrite.
- `#[serde(tag = "type")]` and `content = "..."` are string-literal names the gate cannot read; D-49 could exempt container `tag` and `content` values (architect).
- D-49 wording proposed by the engineer matches what the reviewer saw.

Checks: 78 tests, clippy, fmt, style gate (5 files) pass; `src/` and `ipc-contract.ts` identical to HEAD; mutation runner and newtype probe in the scratchpad.

Orchestrator direction: rewrite the two Rust-source guards on `syn` (dev-dependency, version from the lock file, no new crate), covering tuple fields, qualified `Option` paths and `cfg_attr`; keep the TypeScript scanner and add the nullable top-level alias check; remove the support module parts that become unused; builders or direct formatting for violation records. VERSION_BASELINE.md gets a `syn` row in the WP commit.

## Engineer round 1 fixes (summary)

- Optional-field and rename guards rewritten on `syn` 3.0.10 (`full`, `visit`) with `proc-macro2` 1.0.107 (`span-locations`, for line numbers) as dev-dependencies; both already in the lock file, only dependency edges added. Declared in the workspace `desktop/Cargo.toml` (outside the brief's path list; accepted by the orchestrator as the workspace pattern).
- New rules beyond the request: `Option` nested in another type and `type` aliases hiding an `Option` fail (follow from "never null"; accepted by the orchestrator).
- TypeScript guard also flags nullable top-level aliases and `null` anywhere in a top-level union.
- One support file `tests/support/contract_sources.rs`; no `allow(dead_code)`; `AttributeItem` uses a `bon` builder; violations formatted directly.
- Mutations all fail then pass: `DisplayLabel` newtype, qualified `Option`, `cfg_attr` rename, `f64`, field rename, missing `skip_serializing_if`. 87 workspace tests; clippy, fmt, style gate (7 files) clean; `src/` and `ipc-contract.ts` identical to HEAD.

## wdt-code-reviewer, round 2

Verdict: APPROVE

- Newtype probe caught by the nullable guard (alias `DisplayLabel = string | null`) and the optional-field guard (tuple field contains Option).
- Mutation runner: 15 of 15 caught, including the three round 1 misses (tuple variant, qualified `std::option::Option`, `cfg_attr` rename) and the two new rules (nested Option, alias hiding an Option).
- `Cargo.lock`: no `[[package]]` added or removed; `syn` and `proc-macro2` already locked at their latest versions; `span-locations` only through a dev-dependency.
- The two extra rules fit D-49's intent ("Option never encodes three states", "Rust never sends null").
- Checks: 87 workspace tests, clippy, fmt, style gate (7 files) pass; `src/` and `ipc-contract.ts` identical to HEAD.

Non-blocking: long-function suspects `nullable_declarations` (about 44 lines), `check_named_field` (about 45), `collect_nested_items` (about 38); a parse-and-visit skeleton repeated in two guards; the Rust guards cannot see Option fields of types from other crates (D-43 forbids those crossing IPC).

Routed by the orchestrator: VERSION_BASELINE.md rows for `syn` and `proc-macro2` in the WP commit; D-49 amendment (Option always exports as `?: T | null` under specta-serde 0.0.16, nested Option and alias rules, any rename banned, Option in tuple positions banned, container `tag` and `content` values exempt from the identifier rule) to the architect.

Security and design reviews: not required (no tags; test-only change).
