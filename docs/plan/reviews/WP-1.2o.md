# WP-1.2o reviews

## Engineer report summary (wdt-test-engineer, 2026-12-24, second engineer after an interrupted first one)

- Scope items 1 to 7 and the addition done. 20 new reliability sequences (188 in total), 11 new valid message cases (B1 to B5), no invalid case added. The walk enforces the order of commits in both roles and open waits as far as it can see them (`ledger_open_waits.py`).
- Changed outputs of existing sequences:
  - D-85 point 7, a cancel with a session starts `timedWindow`: `sender-cancel-answered-with-transferNotFound`, `sender-cancel-meets-transferCompleted`, `sender-cancel-with-a-session-and-crossing-answer`, `sender-clipboard-sync-turned-off`.
  - D-85 point 7, the running window is kept: `sender-cancel-without-a-session-then-connects`, `sender-clipboard-restart-cancels-with-superseded`.
  - D-85 point 5: `sender-receiver-storage-pause-resends-after-continue` starts chunk (0,0) again.
  - D-85 point 2, only `journalCommitted` steps added: the 13 out-of-order sequences.
- Planted defects: 28 sequence mutations, one wrong cancel reason, 14 open-wait tests, 3 commit-order tests, all caught (two only after rules were added).
- Test code changed: `test_answers_do_not_go_back` replaced (it allowed what point 2 forbids), `test_commit_order.py` and `test_walk_ledger.py` inputs, field checks (range intersection, jitter 200 on `sourceInspected`, `entryEndRecorded` may be committed again).
- Size about 1,640 hand-written lines, above the 1,500 line rule; accepted by the orchestrator, because the walk rules and the sequences that prove them belong together.
- Pins to change: `desktop/crates/wdt-protocol/tests/message_vectors.rs` line 167, 423 to 434; `android/core/protocol/src/test/kotlin/com/revik/wdt/protocol/ProtocolVectorConformanceTest.kt` line 65 16 to 17, line 67 9 to 10, line 68 18 to 20, line 69 6 to 8, line 72 15 to 20.
- Open question for the architect: the order of `pauseChanged.reasons` with two reasons is not specified; the vectors assume the order of addition, oldest first.

Orchestrator rerun: `--check` up to date, 346 generator tests pass, style gate clean, changed paths match the report. The Rust and Kotlin runs were not repeated.

## wdt-code-reviewer (opus), round 1: REQUEST_CHANGES (walk rules and README only; every expected output is right)

Read step by step against 7.14: 7 changed and 20 new sequences, the 11 message cases, all table rows. Exactly 20 old sequences changed; the 13 gained only `journalCommitted` steps.

Blocking:

1. `tools/vector-generator/ledger_sender_chunks.py:122`: `observe_read_failure` leaves the stream in `resend_when_sent`. If the chunk in progress at a storage continue then fails to read, the next chunk on that stream is wrongly queued again. In `sender-storage-pause-continue-resends-the-chunks-of-stream-0`, with step 8 as `chunkReadFailed` (2,0), the walk refuses the correct step 10 and demands (0,0) again. Row 36 covers only the chunk that was in progress. Discard the mark and add a test.
2. `ledger_restart_backoff.py:25`: any `userCommand` except `cancel` in `waitingForDevice` resets the backoff, so `pause` and `continue` do too. Row 9 resets only on `peerSeen`, `networkChanged` and `retry`. It matters when a running connect attempt then opens the session.
3. `ledger_open_waits.py:98`: a `wait` chunk is tracked only if its entry is already listed. Removing `setChunkDisposition` from `receiver-chunk-waits-for-an-unlisted-entry` step 6 passes the walk and the field checks. This is a row of the rule 6 table.
4. "Names in messages" (N3) is modelled for chunks only.
   - `ledger_done_entries.py:61` counts both elements for one entry in `entryCompletionBatch`; the text says the first counts. The walk accepts the wrong form and refuses the right one, and `tests/field_content_checks.py:196` takes the last element.
   - `entryCompletionBatch` and `entryRestartRequest` for an entry the receiver was not told of, and `entryEndBatch` and `entryUnavailable` for an unlisted entry, must give nothing. The walk refuses that correct empty output.
   - No sequence covers either point. Section 11 item 12 does not list them, but the brief asks for N3.
5. `tools/vector-generator/README.md` is unchanged and stale: it lacks the checks `pendingCancel`, `named`, `owedExchange` and the 8 new ledger files. Vectors README line 207 lists the `schedule` choice as "Not checked" and "checked since WP-1.2o" in one sentence. (Read, not reproduced.)

Non-blocking:

- N1. Waits the walk misses and no README or report names. Planted and accepted: a missing `computeEntryDigest` in either role outside the first report; a lost data stream without `streamReconnect`. Asked for and never answered: `createEntry` 1 (step 11) in `receiver-resume-check-is-answered-while-a-commit-waits-for-its-repeat` and `receiver-transfer-end-drops-the-held-commits`; `openSession` 1 (step 18) in `sender-second-restart-that-the-receiver-asks-for-waits-for-the-backoff`. Rule 6 wants one answer each. Name these in the README, and preferably answer them.
- N2. `ledger_open_waits.py` `check_repeated_work`: a `publishEntry` repeated at the lift of the wrong reason passes (`receiver-each-storage-reason-repeats-what-it-stopped` step 21, before the commit). Check both directions.
- N3. `tests/wait_defects.py:90`: "the dropped commit is answered" fails because the state is terminal, not because the commit was dropped. Insert the answer in `ending` without output; the drop rule then refuses it.
- N4. `bytesStillToAllocate` 6144 in `receiver-each-storage-reason-repeats-what-it-stopped` step 21 and `receiver-resume-check-is-answered-while-a-commit-waits-for-its-repeat` step 21: 7.6 step 3 gives at most 4096, because entry 0 is verified or has an outcome. Outputs do not change.
- N5. `ledger_commit_order.py`: `open_commits` and `lost_journal` are unused. `SenderChunks` is about 230 lines, and `OpenWaits` mixes both roles with storage repeats; both are SRP suspects.
- N6. `pauseChanged.reasons` order: the text does not settle it. Oldest first makes "newest own reason" the last element, also after a restart from records. Neither the walk nor the field checks notice a swap. The architect should add one sentence to 7.14, and the walk should check it.

Orchestrator direction: N6 and the section 11 item 12 gap go to wdt-architect first; then the engineer fixes 1 to 5 and N1 to N6 in one pass.

## wdt-architect, answer to finding 4 and N6 (2026-12-24)

Text only, revision stays "2026-12-24, FU-103"; D-85 point 9 extended, point 13 added. Oldest first confirmed. Messages whose names leave nothing give no output, except in `offering` and `deciding`, where they get `unexpectedMessage` as before. Sequences to add (section 11 item 12, "Waits (D-85)"):

- a. Sender, acknowledgement with elements {0,[[0,0]]} and {0,[[1,1]]}: `chunkAcknowledged` twice, one `chunksAcknowledged` with both chunks, `computeEntryDigest` 0. Later `entryCompletionBatch` {0 verified},{0 failed}: one `entryOutcomeReceived` verified, one `entryCompleted`.
- b. Sender, journal has entries 0 and 1, report has `manifestEntryCount` 1. Before the batch is sent, `entryCompletionBatch` {1} and `entryRestartRequest` {1, count 0}: `[]` each. Then the listing sends the batch with entry 1, and chunk (1,0) starts as usual.
- c. Receiver, chunks of entry 0 verified, `entryEndBatch` {0,D1},{0,D2}: one `entryEndRecorded` with D1, one `entryEnded`, `computeEntryDigest` 0; result D1 gives `publishEntry` 0.
- d. Receiver, entry 1 unlisted: `entryEndBatch` {1} and `entryUnavailable` {1}: `[]` each. Then its `manifestBatch` gives the normal outputs, and a new `entryEndBatch` {1} gives `entryEndRecorded` and `entryEnded`.
- e. Receiver, start with own reasons [storageUnavailable, userRequested, insufficientStorage]. After `partialEntriesChecked`: `transferPause` insufficientStorage, `resumeState`, `transferResumed`. User `continue`: only `pauseChanged` [storageUnavailable, insufficientStorage]. User `pause`: `pauseChanged` [storageUnavailable, insufficientStorage, userRequested], `transferPause` userRequested, `transferPaused`.
- f. Sender gets `transferPause` storageUnavailable, insufficientStorage, storageUnavailable: records [S], [S,I], [S,I], each with `transferPaused`.

The walk must accept `[]` for b and d and still demand the error in `offering` and `deciding`. `tests/field_content_checks.py:242` sorts `reasons`, so it cannot see a swap.

## Engineer round 2 summary (wdt-test-engineer, 2026-12-24)

Findings 1 to 5 and N1 to N6 fixed; sequences a to f added, derived independently, no conflict with the architect. No existing output changed; steps with empty output added to three sequences (`entryCreated` step 12 twice, `connectFailed` step 22). 194 reliability sequences. `ledger_open_waits.py` split into sender waits, receiver waits, storage repeats and digest requests; `SenderChunks` split. Undoing each fix in a scratch copy (13 mutations) made a test fail every time. One older expectation changed: `test_a_second_outcome_of_one_entry_is_refused` is now refused by the table before the ledger. Rust and Kotlin fail only the count pins; pins unchanged from round 1. Interop not run.

## wdt-code-reviewer (opus), round 2 (narrow): APPROVE

Findings 1 to 5 and N1 to N6 confirmed by repeating the round 1 mutations; sequences a to f read step by step and correct; no existing expected output changed; the split lost no check. Checks run: style gate, `--check`, 351 generator tests. Not run: Rust, Kotlin, interop.

Non-blocking, carried to FU-107:

- N7. `transition_tables.json` sender row 45: an `entryRestartRequest` with the entry's own count and output `[]` is accepted when the step has no `via`, or `via` "stale". Compare the request's `restartCount` with the entry's own (lower, equal, limit). No shipped step is wrong.
- N8. `ledger_storage_repeats.py` `check_repeated_work`: a `createEntry` for an entry that nothing stopped passes at a lift. Refuse it, or name it under "Not seen by the walk" in the vectors README.

## wdt-security-reviewer (opus), round 1: REQUEST_CHANGES (B1, text only; vectors, table rows, pins and generator can stay)

From reading, except where marked "run" (scratch copy).

Blocking, introduced by D-85:

- B1. PROTOCOL.md 850, 1125; D-85 points 4 and "Accepted: a hostile sender ...". The 4,096 limit does not bound what it was added for (S5 of WP-1.2m). It counts only records whose commit is not committed. An entry whose manifest commit succeeded but whose `createEntry` is unanswered, or was stopped by storage, is not counted.
  - Attack: an accepted sender lists files larger than the free space. The first `createEntry` pauses with `insufficientStorage`; the small manifest commits keep succeeding and `paused` still takes `manifestBatch`. Up to 10,000,000 stopped creations pile up and are all issued again in one step at the lift. Slow storage gives the same backlog without a pause. After a restart, point 6 can issue millions of `createEntry` for directories in one step. Inferred: hundreds of MB, an out-of-memory kill on the legacy flavor.
  - Run: the walk accepts 5,000 listed files with every commit `committed` and every `createEntry` but the first unanswered.
  - Rule: a listed entry counts once, from its `manifestBatch` until its manifest commit is committed and its `createEntry` gave `created` (file) or its outcome is committed (directory, failed entry). The other counted records stay. Recheck the honest figure of 2,300 and correct the "about 17 MiB" sentence. Engine unit test: 4,097 stopped creations with all commits committed.

FU-106, low to medium, can wait until before WP-1.6 and WP-1.7. Run: the walk accepts every step.

- A directory has no chunk, so "all chunks verified" is true and `publishEntry` runs on it. The driver reserves a name and moves a part file that does not exist: possibly an empty file, the directory's name taken before `createEntry`, a second outcome (`failed` after `verified`) and wrong counts. With another digest the receiver asks for a restart of a directory. After a stop, point 6 starts `createEntry` and `computeEntryDigest` together. No path escape, no replaced file, no foreign content.
- The sender text has the same gap (PROTOCOL.md 933 and 7.3 step 10, line 553): it asks for a digest and an end for a reported directory without an outcome. `sender-asks-for-no-listing-while-paused` step 14 already expects none.
- Rule: only files have chunks, an end, a digest, `publishEntry` and restarts. An `entryEndBatch`, `entryRestart` or `entryRestartRequest` that names a listed directory is `malformedMessage` for the transfer, whatever its outcome. One vector for each role.

Non-blocking, before WP-1.6 and WP-1.7 (there before D-85, except S3 in part). Numbered S here; the report calls them N.

- S1 (medium). PROTOCOL.md 900, 950, 951. A hostile receiver repeats `entryRestartRequest` for a done entry; each gives another `inspectSource`, or `entryUnavailable` with a message and a commit. No rate limit, and no limit on the sender's open commits. Rule: a request for a done entry, or while an `inspectSource` for it is outstanding, gives nothing.
- S2 (medium). PROTOCOL.md 984, 1019, 1026, 1027. No receiver rule for late results. Honest flow: `createEntry` stopped by full storage, then `entryUnavailable` fails the entry, then the lift creates its part file again and nothing deletes it. A second outcome is also possible, and a digest result asked for before a restart can meet the new part file. Rule: an entry has one outcome; `entryCreated`, `entryDigestComputed`, `entryPublished` and storage repeats for an entry with an outcome do nothing except delete what they created. A restart drops the recorded end and outstanding results.
- S3 (medium). PROTOCOL.md 579, 839. The outcome record has no counts, yet point 12 makes "completed without the sender, answered up to 7 days later" normal. An answer with `failedEntryCount` 0 makes the sender show plain "completed". Rule: a completed record keeps `verifiedEntryCount`, `failedEntryCount` and `receivedBytes`.
- S4 (low). PROTOCOL.md 838, 952, 953, 1031. Repeated `transferPause` is bounded at 60 a minute, which is 86,400 records a day during a pause without a time limit, and `started` hands over all of them. It contradicts "Repeats change nothing" (570). Rule: the journal keeps only the latest `pauseChanged` per side and the latest `retentionConsumed`. The new vector can stay.
- S5 (low). PROTOCOL.md 1009. `entryRestart` for an entry with an outcome deletes and records as if it had none; an honest sender can send this. Rule: it gives nothing, and the report confirms it.
- S6 (tool, FU-107). `transition_tables.json` 2865, 2961, 3193: a second storage result while the reason is in force must give no output (PROTOCOL.md 983), but the walk refuses the empty output (run for `entryCreated`).
- S7. Threat model, section 10: each side bounds the outstanding work a peer can cause, not only open commits.

No finding: timers, window, restarts and storage looks are bounded; no failed or unlisted entry is shown as received by the receiver; cancel goes no further than the first case of 7.5 step 9; silence on unknown names hides and reveals nothing; the generator is safe.

Orchestrator direction: only B1 is fixed in this package. FU-106 and S1 to S7 change rows, records and vectors, so they become one decision and WP-1.2p after the push, before WP-1.6 and WP-1.7.

## wdt-architect, answer to B1 (2026-12-24): pacing instead of counting

The proposed counting rule would end honest transfers (a folder of thousands of rejected files) and does not bound a restart. New rule (7.14 rule 5, section 8 "Entries in work"): `createEntry` has 500 places and `computeEntryDigest` 500. An entry holds its place while that output, or the `publishEntry` after a digest, is unanswered or due again after a storage pause, and then until its outcome, if it has one, is committed. Others wait in the journal and get free places in ascending `entryIndex` at the end of each step. Pacing never ends a transfer. A chunk whose entry waits is released when a storage pause begins or the entry gets an outcome.

- Limits: 4,096 unfinished manifest entries plus 16,384 other unfinished records.
- Sender: a listing also stays open while a chunk is held for a read retry.
- Honest sender: at most 2,512 of 4,096. The 16,384 is a rate argument, not a structural bound.
- Memory, hostile sender: about 29 MiB, or 53 MiB with two-byte strings, above the 24 MiB legacy budget; recorded as accepted in D-85. Computed, not measured.
- Engine tests in section 11 item 12, among them 4,097 stopped creations with all commits committed (stays `paused`, 500 `createEntry`, not `limitExceeded`).
- No row, message, schema or expected output changed; `--check` up to date.
- For the vector engineer: `ledger_listing.py` does not know the read-retry condition; vectors README line 225 names only the 4,096 limit.
- For S2: an entry that fails while its creation is stopped keeps its place until the lift. For S7: outcome commits after a third `digestMismatch`, the index list of `checkPartialEntries`, the recorded ends of waiting entries.

## wdt-security-reviewer (opus), round 2 (narrow, commit 397f06f): APPROVE

From reading and arithmetic; nothing was run. Pacing bounds B1 during a pause, with slow storage, at a lift and after a restart. No deadlock and no starvation found. An honest sender cannot reach 4,096. The listing cannot stay open forever. Carried to WP-1.2p, before WP-1.6 and WP-1.7:

- P1 (medium, extends S7). Recorded entry ends grow without a limit while every commit succeeds: the sender lists up to 10,000,000 files and sends an `entryEndBatch` for each without a chunk; the row at PROTOCOL.md 1026 records each one, and the digests alone are 320 MB. An honest transfer of very many small files can build a backlog too. So "about 29 MiB" in D-85 is not the full hostile figure; correct it. Rule: the sender holds further ends back while 4,096 entries whose end it sent have no outcome; the receiver ends the transfer with `limitExceeded` past 16,384 recorded ends without an outcome, committed or not. The architect rechecks the margin (repeated ends after a report).
- P2 (low to medium). Wrong end digests: each mismatch frees its digest place at once and leaves a pending restart request, and all go out again in one step after every report (1015). Rule: an entry keeps its digest place until its restart is applied or it has an outcome.
- P3 (low, text). Chunks are released only in a step in which a storage pause begins (851). A chunk of an unlisted entry whose batch arrives during the pause, with all places held, waits until the lift. Rule: release a chunk whenever its entry waits for a place while a storage pause is in force.
- With S2: if the repeat for a failed entry is dropped, its place is freed in the same step.
- FU-106 gets more likely past 500 entries (a digest place can be free while the directory still waits for `createEntry`). WP-1.2p stays a hard gate.
- For the engine briefs (WP-1.6, WP-1.7): keep held paths as UTF-8 bytes, and read the path of an entry in work from the journal only when its work starts.
- Past 16,384 the failure is permanent, not resumable: partial files are deleted, published files stay. Accepted as a remote case until P1's sender rule.

## Last change after approval, confirmed by the orchestrator (OR-5 rule 3)

`ledger_listing.py`: a listing stays open while a chunk is held for a read retry, proven by `test_a_listing_stays_open_while_its_chunks_are_held_for_a_read_retry`; the vectors README names the new limits and places. No vector JSON changed. Orchestrator rerun: `--check` up to date, 352 generator tests pass, style gate clean. The count pins are changed by wdt-test-engineer in lane E instead of the two lane engineers (six numbers, one pass).
