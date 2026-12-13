# WP-0.2: Version baseline

- Owner agent: wdt-researcher
- Lane: Docs
- Path scope: `docs/research/VERSION_BASELINE.md`, new files `docs/research/binding-generator.md`
- Tags: none
- Depends on: none
- Size estimate: M

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. The researcher does not commit. The orchestrator commits after the reviews.

## Goal

`docs/research/VERSION_BASELINE.md` lists, for every tool and library the plan uses, the verified latest stable version, the date checked, the license, the minimum SDK or platform, and a source link. Every SEED row is re-verified. Android libraries have both a modern version and a legacy pin (newest version that still supports minSdk 19). The TypeScript binding generator for Rust types is chosen.

## Scope

- Re-verify every SEED row and fill every "verify" cell in VERSION_BASELINE.md. Today is 2026-12-13; use that as the checked date.
- Confirm one compatible set of Kotlin, the Metro compiler plugin, AGP, Gradle and the JDK (Metro is tied to specific Kotlin versions; AGP sets the minimum Gradle and JDK). State the set explicitly in a "Compatible toolchain set" section.
- For each AndroidX and other Android library: latest stable (modern flavor, minSdk 24, compileSdk 37) and the newest version whose minSdk is at most 19 (legacy flavor), with the source for the minSdk claim. Note which AndroidX libraries raised minSdk to 21 or 23 and in which version.
- Add rows for every library named in `docs/architecture/ARCHITECTURE.md`, `docs/architecture/DECISIONS.md` and the agent files in `.claude/agents/` (read-only): Rust crates (tokio, snow, serde, blake3, rusqlite or sqlx per the decisions, keyring, tauri plugins, turmoil, proptest or similar), Angular, Vitest, Playwright, Style Dictionary, Toxiproxy, Roborazzi, detekt, ktlint, Renovate, cargo-deny, BouncyCastle artifact choice for API 19, ZXing, CameraX, Inter and JetBrains Mono fonts.
- Choose the generator for TypeScript bindings of Rust types (candidates: tauri-specta, ts-rs, specta alone). It must work with Tauri 2, emit output that can be produced without comments (or with comments removable by a generator option, not by post-processing hacks), and handle serde `camelCase` and tagged enums. Write the comparison and the recommendation with sources to `docs/research/binding-generator.md`.
- License column must flag anything that is not Apache-2.0, MIT, BSD or similar permissive, and especially any GPL or LGPL dependency.

## Out of scope

- Any file outside the path scope. Changes to ARCHITECTURE.md or DECISIONS.md go to SHARED FILE CHANGES PROPOSED in the report (the orchestrator routes them to the architect).
- Choosing between architecture options other than the binding generator.

## Inputs to read

- `docs/research/VERSION_BASELINE.md`, `docs/research/PLANNING_RESEARCH.md`
- `docs/architecture/ARCHITECTURE.md`, `docs/architecture/DECISIONS.md`
- `.claude/agents/*.md` (read-only, for named libraries)
- `docs/design/DESIGN_TOKENS.md` (fonts, Style Dictionary)
- `CLAUDE.md` rule 7 (latest stable, pins only where an old OS forces them)

## Acceptance criteria

1. No cell in VERSION_BASELINE.md reads "SEED", "verify" or is empty where a value is expected.
2. Every row has a source link and the checked date.
3. The compatible toolchain set (Kotlin, Metro, AGP, Gradle, JDK) is stated with the source for each compatibility claim.
4. Every library named in ARCHITECTURE.md, DECISIONS.md and the agent files has a row; the report lists any it could not find.
5. `docs/research/binding-generator.md` gives a recommendation with sources and a test of comment-free output (describe the option or command that produces it).

## Required tests

- None (research). Reliability: none.

## Commands to run

- `grep -n -i "seed\|verify" docs/research/VERSION_BASELINE.md` must print nothing (or only words inside sources that are not placeholders; explain any remaining hit).

## Notes from the orchestrator

- Do not guess versions. If a source cannot be reached, mark the row "unverified" with the reason, and list it in the report.
- Report any finding that contradicts a decision (for example a library that no longer supports API 19) as a conflict; do not silently pick.

---

## Outcome (filled by the orchestrator after the commit)

- Commit SHA: 1beebb8
- CI run: none (no workflows before WP-0.5)
- Review rounds: 2
- Follow-ups created: FU-4 (architect version decisions)
