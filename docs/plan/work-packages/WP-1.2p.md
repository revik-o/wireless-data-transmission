# WP-1.2p: conformance vectors for D-86

- Owner agent: wdt-test-engineer
- Lane: E (exclusive)
- Path scope: `tools/vector-generator/`, `docs/protocol/vectors/`, and, only if a count changes, the count pins in `desktop/crates/wdt-protocol/tests/message_vectors.rs` and `android/core/protocol/src/test/kotlin/com/revik/wdt/protocol/ProtocolVectorConformanceTest.kt`
- Tags: protocol, security
- Depends on: D-86, PROTOCOL.md revision "2026-12-24, FU-106", security review of the text approved (`docs/plan/reviews/WP-1.2p.md`). Pushed together with the documents. Blocks WP-1.6 and WP-1.7.

## Sources

D-86 in `docs/architecture/DECISIONS.md`; PROTOCOL.md 7 items 6, 8 and 9, 7.3, 7.5 step 10, 7.6, 7.13, 7.14, 8, 11 items 4 and 12 ("Entries (D-86)"); `docs/plan/reviews/WP-1.2p.md` (the lists of rows and sequences); `docs/plan/reviews/WP-1.2o.md` (N7, N8, S6).

## Scope

1. `transition_tables.json` follows the changed rows: sender 28, 42, 45, 46; receiver 15, 25, 26, 28, 31, 32, 33, 35. The `removePause` procedure has the new order: commits, then `createEntry`, then `publishEntry`.
2. The 17 existing sequences that change, as listed in the review file: 10 with counts in `transferEnded`, 4 with a new `entryOutcomeReceived` at the report, 2 with `computeEntryDigest` written twice unanswered, 1 to rebuild. Any other existing sequence whose expected output changes is reported, not adjusted.
3. Every new sequence of section 11 item 12 "Entries (D-86)", including the four added in the answer to security round 1. No committed sequence covers B1 and B2 of that review, so none may be left out.
4. The walk enforces the new rules as far as it can see them:
   - a message that names a listed directory gives `malformedMessage`; an unlisted entry gives nothing;
   - one at a time for `inspectSource`, `createEntry`, `computeEntryDigest`, `publishEntry` and `hashChunk`; an answer overtaken by a restart counts for nothing;
   - one outcome for each entry; a failure that meets unanswered file work is kept until the answer;
   - no `createEntry` while `publishEntry` is unanswered; no `chunksVerified` for a chunk from before a start over;
   - the lift order of `removePause`;
   - the three counts of `transferEnded` agree with the outcomes;
   - the sender's window and listing size (768 and 200). The receiver bound (1,024) if it needs no large sequence, otherwise name it as not modelled.
5. Tool gaps (FU-107): N7 (the request's `restartCount` compared with the entry's own), N8 (`createEntry` repeated for an entry that nothing stopped), S6 (a second storage result while the reason is in force gives no output).
6. Both READMEs. Replace the D-85 limits and places, and name what the walk does not see.

Store and driver tests of section 11 item 12 belong to WP-1.6 and WP-1.7, not here.

A changed or new expected value is derived twice, from the tables and by reading 7.14. If the derivations differ, or differ from the architect's lists, stop and report it.

## Size

Expected at 1,000 to 1,500 hand-written lines (vector JSON not counted). Past 1,500, stop at a coherent point (scope 1, 2 and 5 first) and report what is left.

## Acceptance

- One planted defect for each new rule and each new sequence, each refused for its intended reason. For items 4 and 5, a test that fails without the rule.
- `generate_vectors.py`, `--check`, the full generator tests and the style gate pass.
- `cargo test --workspace` and `:core:protocol:test :core:conformance:test` pass, with count pins as the only edits outside the generator.
- Memory of the walk stays bounded for 2^53-byte entries.
- No git writes, no comments in code, full names, no skipped tests, no check weakened to pass.

Report under 40 lines: each scope item; changed outputs of existing sequences with reasons; planted defects; test expectations that changed; commands with results; pins; uncertain points and spec questions; the exact list of changed paths.
