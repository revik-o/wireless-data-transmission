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
