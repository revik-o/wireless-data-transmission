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
