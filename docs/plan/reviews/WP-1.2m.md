# Reviews: WP-1.2m

## Engineer report summary (wdt-test-engineer, 2026-12-24)
- 219 files, 1,887 cases. New `resume/report-checks.json` (27 cases) and 9 reliability sequences; two sequences beyond the list (failed hashes, sender side of `insufficientStorage` at 2^53-1). No expected value changed beyond the brief's list.
- One-rule proof: each of 17 rules switched off changes only its own cases. Planted defects 58 of 58 caught.
- 292 generator tests, `--check` and style gate pass.
- Rust fails now, for WP-1.3k (10): `chunkAcknowledgementBatch` and `chunkRejection` chunkIndex 2^30; `resumeState` repeated partial, descending partials, completed range at count, failed range at count, partial at count with chunk range, chunk index 2^30; `transferOffer` image with 0 entries, files 2 items 1 entry.
- Kotlin fails now, for WP-1.4a4 (7 and 1): the six `resumeState` cases, `transferOffer` files 2 items 1 entry; `VectorCopySelfCheckTest` loads every `resume/` file as `ResumeVectorCase` and needs a loader for the new shape.
- No Rust or Kotlin test runs `reliability/` or `report-checks.json` yet. `report-checks.json` belongs to WP-1.3k and WP-1.4a4, `reliability/` to WP-1.6.
- Specification questions: Q1 7.6 step 1 compares free space with the uncapped size plus reserve while `availableBytes` is capped, so a device reporting the cap is judged insufficient with equal numbers. Q2 does "leave every queue and window" of `entryUnavailable` also drop reported chunks awaiting `hashChunk`? Q3 after `loseSessions`, does an unanswered `openSession` still count as waiting in `startStreams`? None is encoded.
- To confirm: journal entries in `report-checks.json` carry an optional `outcome`.

## wdt-code-reviewer (opus), round 1: APPROVE
No wrong expected value: own checker 27 of 27 on `report-checks.json`, all message changes and all 10 sequences recomputed against 7.14. `outcome` in the journal entries and both extra sequences are justified. "Commit before write" holds against crashes, lost commits, restarts, pause and streaming (by reasoning).

For the architect (two honest flows can hang because of the "known outcome" wording; no vector is wrong):
- S1 `entryUnavailable` is lost with its session after `entryUnavailableSent` was committed. If that counts as an outcome "the sender knew before" (PROTOCOL.md:905), nobody sends it again and the transfer never ends. Only `entryOutcomeReceived` is an outcome.
- S2 7.3 step 10 says "the sender's journal has", 7.14 says "knew before". If a receiver reports an outcome whose commit is still open and then crashes, the entry is never sent again. Use the journal wording in both, and "committed outcome" in step 9.
- Q1 compare `availableBytes` with the capped `requiredBytes`, also in 7.6 step 3.
- Q2 waiting reported chunks leave the queue; hashes already asked for stay outstanding, and a result for an entry that is done or unavailable gives only the next `hashChunk`; the same for a late `chunkReadFailed`.
- Q3 an unanswered `openSession` still counts as waiting; only its `sessionOpened` or `connectFailed` clears it, in any state.
- `outcome` belongs in the field list of section 11 item 8.

Missing cases, added in amendment 1:
- N1 `report-checks.json`: page 1 completed [3,3] and partial 1, page 2 partial 2: `malformedMessage`, page 1 (from 0). A checker that remembers only the last element in array order passes today.
- N2 page 1 partial 3, page 2 completed [4,4] and partial 1: `malformedMessage`, page 1. A checker that tests only the first element of a page passes today.
- N3 receiver: a restart whose commit is still open when `partialEntriesChecked` arrives gives the count before it.
- N4 sender: session lost after a non-last page; the next report does not include that page.
- N5 sender: a batch sent on an earlier session of the same run, then a report with a lower count: no `startChunk` until the batch is sent again.
- N6 sender: `entryCompletionBatch` ends an entry whose reported chunk waits for its hash: that chunk is skipped.
- N7 sender: a pending restart confirmed by a completed or failed range (7.13 step 2).
- N8 one sequence each for S1 and Q2. The hold of 7.14 rule 1 is driver work and needs a named test in the driver WP.
- Style: repeated `SAFE_INTEGER_MAXIMUM`, `CHUNK_BYTES`, `DONE_RANGES`.

## Amendment 1 (engineer, 2026-12-24)
- 235 files, 1,905 cases, 163 sequences. New: 2 report checks (N1, N2) and 16 sequences (N3 to N7, S1, Q1, Q2, open commits, waiting `openSession`, a late data `sessionOpened`).
- Changed expected values in two existing sequences: `sender-waits-for-the-device-then-sees-it` as briefed; `sender-network-change-and-commands-before-a-decision` had a `sessionOpened` for stream 1 in `offering` that answers no `openSession`; the step is removed.
- The walk enforces for every sequence: one answer per `openSession`, done entries, committed-only reports, capped comparison. No other existing sequence fails.
- Planted defects 90 of 90 caught, both weak checkers of N1 and N2 included. 306 generator tests, `--check`, style gate pass. Lists of failing Rust and Kotlin cases unchanged.
- Not covered: "an entry that got an outcome while the check ran does not count as lost" (7.14, `checkPartialEntries`).

## wdt-code-reviewer (opus), round 2: APPROVE
S1 and S2 are closed, no new hang found. All 16 new sequences, both report checks and both changed sequences recomputed: no difference. The removed step was impossible; its row stays covered.

Open, amendment 2:
- S3 (older than this amendment): the commit of `manifestEntriesReceived` fails for storage, `closeBatch` still commits `chunksVerified` for those entries, and the receiver stops during the pause. After the restart its count is lower than its verified chunks, `partialEntries` reports a range at or above the count, and section 6 rule 5 ends the transfer. Proposed: at `started` with records, chunks and outcomes of entries at or above the committed manifest count do not count and are not reported; only restart counts stay. Case: records with such a chunk, and a report without it.
- C1 late answer in `connecting`: `connectFailed` 1 gives no output and no second backoff, and stream 1 opens again after the report. An implementation that takes it for stream 0 passes every case today.
- C2 `publishEntry` 0 unanswered, session lost; after the resume `checkPartialEntries` [0] runs; `entryPublished` 0 arrives, then `partialEntriesChecked` with lost [0]: no `deletePartFiles`, no `entryProgressLost`, no `entryRestarted` trace; with the outcome commit open the report has partial (0, 0, [[0,0]]).
- C3 (optional) the same filter for "No entry lost" in the storage-return row.

## Amendment 2 (architect and engineer, 2026-12-24)
- S3 is fixed at the commit instead of at `started` (D-84 point 13): the receiver driver writes commits in order, and nothing about an entry passes a failed commit about an entry. Point 14: `started` restarts `freeSpaceCheck`, so a storage pause ends after a restart.
- New sequences A, B (S3), C1, C2, C3: no difference to the values given in advance.
- Five existing receiver sequences broke the commit order; only `journalCommitted` steps were added, no output changed.
- Not enforced: 11 sequences leave a `pauseChanged` or `retentionConsumed` commit unanswered and answer a later one.
- Readings to confirm: a `chunksVerified` issued after the repeated commit just queues behind it; with two storage reasons, commits repeat when the reason of their own failure lifts.
- Planted defects: 24 new, all caught; 114 of 114 in total. 327 generator tests, `--check`, style gate pass; failing Rust and Kotlin lists unchanged.

## wdt-code-reviewer (opus), round 3: APPROVE
Points 13 and 14 close S3. A, B, C1, C2 and C3 recomputed: no difference. Six existing files gained only `journalCommitted` steps (not five: also `receiver-stale-entry-restart-is-ignored-before-the-size-check`, missing in the README).

Before WP-1.6 (FU-103), none changes a present expected value:
- S4, can block forever: a read of the journal waits for all earlier commits, and a held commit counts as open. If `checkPartialEntries` follows that, it waits for the held commits, they wait for the repeat, and the repeat waits for `storageUnavailable` to lift, which needs `partialEntriesChecked`. Say that `checkPartialEntries` reads committed chunks and never waits for a held commit.
- S5, no bound: in `paused` the receiver still takes `manifestBatch` and keeps every record until the repeat, up to 10,000,000 entries from a hostile sender. An honest sender also goes on listing batches of directories, because `schedule` (3) runs in `paused`. Proposed: list only in `sending`; `limitExceeded` past a fixed number of held records.
- S6: `storageUnavailable` can come from a commit result or three write failures with the storage never gone; the driver must look again at intervals while that pause is in force, not only at `started`.
- S7: held commits are dropped once `transferEnded` is issued.
- Reading 1: a `chunksVerified` issued before the repeat ends at once; issued after it, it waits behind it and gets its storage result if the repeat fails too.
- Reading 2: in `removePause`, "then, also when another own reason remains, ... for what this reason stopped".
- 13 sequences answer commits out of order (also `sender-journal-commit-failure-fails-the-transfer` and `sender-stalled-data-stream-is-closed-and-reopened`): add the missing answers, then enforce the order for every commit in both roles.
