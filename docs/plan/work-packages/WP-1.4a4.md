# WP-1.4a4: Kotlin `core/protocol` part 4: chunk, entry and clipboard messages, and D-84

- Owner agent: wdt-android-engineer
- Lane: A (android)
- Path scope: `android/core/protocol/`, `android/core/conformance/` (protocol suites only)
- Tags: protocol, security
- Depends on: WP-1.4a3 (10de174), WP-1.2m, WP-1.2n, WP-1.3k. After this package all D-84 commits are pushed together.
- Size: two parts with a hard stop of 1,500 changed lines each (`git diff --numstat` plus untracked files). Part 1 is reviewed and committed before part 2 starts.

## Part 1: D-84 on the types that exist (PROTOCOL.md revision "2026-12-24, FU-100": 6 rule 5, 7.3 steps 9 and 10, 7.6, 7.8, 7.11 step 3, 7.13, 8, 11 item 8)

1. N2 of `docs/plan/reviews/WP-1.4a3.md` first: `indexRanges` takes a count range; the chunk index maximum (2^30-1) and the entry index limit have one home each.
2. `resumeState` decoding and encoding: `partialEntries` strictly ascending, completed and failed ranges end below `manifestEntryCount`, no chunk ranges for a partial entry at or above it.
3. `transferOffer`: `files` has at least `itemCount` entries; the answer stays `declined`.
4. The check of a report page against the sender's journal, same verdicts as Rust (`desktop/crates/wdt-protocol/src/{resume_report_check,resume_page_verdict,accepted_resume_page,sender_journal_lookup,journaled_entry}.rs`): malformed, continues with the accepted page and the next check, completes with the accepted page. Only the check builds an accepted page, without the entries of a lower restart count. Kotlin has no move: a check object refuses a second call, also after a journal exception (N3 of `docs/plan/reviews/WP-1.3k.md`). The rules of the message itself are checked again at the start. Linear or logarithmic comparisons, no range expanded, one journal lookup per partial entry.
5. The storage comparison of 7.6 steps 1 and 3: reserve added, both sides capped at 2^53-1, two amounts that cannot be swapped unnoticed.
6. `UncheckedRelativePath` for `relativePath` (S2): `toString` gives the length only; the normal exit returns the path components by 7.8 or nothing; the raw text only for encoding and for display.
7. A runner for `resume/report-checks.json` (36 cases) with its own loader, so that `VectorCopySelfCheckTest` passes; the path cases that concern 7.8.

## Part 2: the last nine messages

`chunkAcknowledgementBatch`, `chunkRejection`, `entryEndBatch`, `entryCompletionBatch`, `entryRestart`, `entryRestartRequest`, `entryUnavailable`, `clipboardItem`, `clipboardFilesRequest`, as in the brief of WP-1.4a3 (points 1, 2, 3, 6 and 7 there). A digest type; `savedRelativePath` as a display-only type. `typesNotYetDecoded` and the unjudged cases become empty, and the code that supported them goes away. Clipboard texts, file names and paths never appear in `toString`, exceptions or failure messages.

## Tests that prove something

All shared cases pass, 10 of them fail today (`docs/plan/reviews/WP-1.2n.md`). The shared cases catch the defects listed in `docs/plan/reviews/WP-1.3k.md`; do not repeat them as unit tests, but plant those defects in Kotlin and show that each fails. In addition: a second call on a check, a journal exception, a page that breaks its own message rules. Values on both sides of each limit, lists with several different elements. Report caught of planted and name survivors; scratch copy under `~/.cache/wdt-wp14a4`.

## Acceptance

`cd android && ./gradlew :core:protocol:test :core:conformance:test detektMain detektTest ktlintCheck animalsnifferMain checkLicenses`; `python3 tools/style-gate/style_gate.py check --changed --scope=android/core`. Report under 20 lines per part.

## Amendment 1 (2026-12-24)

Part 2 reached 1,777 changed lines, about 200 of them required deletions. Accepted up to 1,850 instead of a split: a part 2b would need `NotImplemented` and the unjudged code again. No further scope.

## Amendment 2 (2026-12-24, after review round 1 of part 2)

Fix B1 to B6, N1 and N2 of `docs/plan/reviews/WP-1.4a4.md`. The size cap does not apply to this fix round. The 13 surviving defects of the review must each fail a named test.
