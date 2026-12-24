# WP-1.3k: Rust `wdt-protocol` follows D-84

- Owner agent: wdt-rust-engineer
- Lane: B (desktop)
- Path scope: `desktop/crates/wdt-protocol/`; other crates in `desktop/` only where a changed signature forces it
- Tags: protocol, security
- Depends on: WP-1.2m. Not pushed alone: WP-1.4a4 (Kotlin) follows, then everything is pushed together.
- Size: estimate 350 lines with tests, hard stop at 900

## Scope (PROTOCOL.md revision "2026-12-24, FU-100": 6 rule 5, 7.2, 7.3 steps 9 and 10, 7.6, 7.11 step 3, 7.13, 8, 11 item 8; D-84)

1. Decoding and encoding of `resumeState`: `partialEntries` strictly ascending; the completed and failed ranges end below `manifestEntryCount`; no chunk ranges for a partial entry at or above it. Chunk indexes at most 2^30-1 in every message that carries one.
2. `transferOffer` clipboard requirements: `image` exactly 1 entry (FU-101), `files` at least `itemCount` entries; the answer stays `declined`, not malformed.
3. The check of a `resumeState` page against the sender's journal (7.3 step 10) and the rules across the pages of one report, as a pure type that reads the journal through a small lookup (chunk count, restart count, listed count) and never expands a range. It keeps numbers between pages, not pages. A violation is `malformedMessage`.
4. `requiredBytes` and `availableBytes` stop at 2^53-1 through one function that adds the reserve and caps, for the engine to call.
5. A runner for `resume/report-checks.json` (29 cases): verdict, page of the failure, and for accepted cases what the check hands on.

A path type for `relativePath` that shows it is unchecked (S2 of `docs/plan/reviews/WP-1.4a3.md`): `toString` or `Debug` gives the length only, the normal exit is a function that returns the path components by 7.8 or nothing; the raw text stays for encoding and for display after 10.1.

Not here: closing sessions and revocation (WP-1.3j), state machine rules and `reliability/` (WP-1.6).

## Tests that prove something

The 10 failing cases of `docs/plan/reviews/WP-1.2m.md` pass. Values on both sides of each limit. Plant one defect per rule in a scratch copy under `~/.cache/wdt-wp13k`, among them the two weak checkers of N1 and N2 (one remembers only the last element in array order, one tests only the first element of a page); report caught of planted and name survivors.

## Acceptance

`cd desktop && cargo test --workspace && cargo clippy --workspace --all-targets -- -D warnings && cargo fmt --all --check && cargo deny --locked check`; build of `desktop/fuzz` and 60 s of `control_message_decoder`; style gate on `desktop`. Report under 20 lines.

## Amendment 1 (2026-12-24, after review round 1; runs after WP-1.2n)

- B1, B2, N4 and N6 of `docs/plan/reviews/WP-1.3k.md`: the shared cases of WP-1.2n cover them; pin the new counts, and add a unit test only where no shared case can show the defect (`" a "` in `unchecked_text_for_display`, the journal count error on a page without partial entries).
- N1: comparisons of sorted range lists in one linear pass, in decoding and in the check; the rules do not run twice on the same page. Measure the worst page before and after.
- N5: a display-only type for `savedRelativePath`. N7. N8: two amounts that cannot be swapped unnoticed.
