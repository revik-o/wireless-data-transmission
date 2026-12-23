# Reviews: WP-1.2k

## Engineer report summary (wdt-test-engineer, 2026-12-23)
- Generator `--check` clean, 242 generator tests pass. Counts: records 76 to 81, stream-order 31 to 39, json-rules 36 to 54, error 7 to 10, QR codes 112 to 114, reliability files 133 to 135. All 202 existing files carry the new revision stamp.
- Rule 3 conditions are checked after every step. One existing case violated them (`receiver-manifest-completes-without-a-waited-entry`, step 4); moving it to a data stream fixed it.
- Defect check: every new rule makes at least one vector case fail when ignored, except those only visible to unit tests (U+FFFD replacement, rule 3 conditions, early-chunk branch by state, unlisted chunk on control, batch attribution).
- Deviation from the brief: `closeBatch:ofClosedStreams*` instead of `closeBatch*`, which would close every open batch.
- Expected failures until WP-1.3h and WP-1.4a: Rust json-rules 27, 28, 29 and 6 stream-order cases; Kotlin 4 records and 6 stream-order cases, plus pinned counts 81, 39, 114.
- Open 1: the revision stamp "2026-12-23, WP-1.4a" is newer than "2026-12-24, FU-85", which was dated a day ahead. The stamp is a label, not an order; kept.
- Open 2: with two waiting streams, the 7.14 "for each" order is close, batch, close, batch; the table form expects all closes first. No case has two (FU-93).

## wdt-code-reviewer (opus), round 1: APPROVE
Expected values recomputed with an independent script: 81 record, 39 stream-order, 64 json-rules and error cases, 0 differences (14 verdicts, `decoded` members, QR cases and 5 reliability vectors by reading only). Rule 3 ran on 2,092 of 2,092 steps in 135 cases.

Non-blocking, moved to FU-93:
1. `transition_tables.json:2636` (row 24): the walker accepts no close, closing the wrong stream, or cancelling the batch timer without `flushFiles`. Have the ledger compute the waiting streams and require exactly those closes and flushes. The committed vector is right.
2. Two waiting streams: the "for each" order of 7.14 is refused, all closes first is accepted.
3. `docs/protocol/vectors/README.md:194` says an unlisted chunk never reaches the receiver on the control session, but `receiver-chunk-before-the-decision-closes-its-session` feeds that.
4. `json_rule_cases.py`, `identifier_member`: a case without a declared `readableTransferIdentifier` takes the reference value unchecked. Require a declared value.

For wdt-architect, FU-93:
- A1 Section 5 ends the session on an unlisted stream 0 chunk before the machine gets `chunkStarted`, but 7.14 row 23 and section 11 item 12 have the machine receive it in `deciding` and close the session itself. Decide which holds.
- A2 When the manifest completes without a waited entry, section 5 has the driver refuse the record, while row 24 has the machine output `closeSession`. State who closes and which input the machine then gets.

## Addition after the WP-1.4a review, round 2 (2026-12-23)
- stream-order 39 to 42: a DataSegment and a ChunkEnd of chunk 1 whose offset or length equals the bytes received of open chunk 0, and a ChunkEnd with the manifest length after fewer bytes. Each fails when only its check is ignored (0 before, 1 now). `segmentOffset` was already covered by 3 cases; `entryIndex` by 1 each.
- PROTOCOL.md section 11 item 3 should name the cases (text in FU-93).
