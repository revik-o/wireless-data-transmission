# WP-1.3m reviews

## Engineer report summary (wdt-rust-engineer, 2026-12-28)

- All four scope items done, inside the cap: 259 added and 52 deleted in 12 tracked files, 508 lines in 3 new files. No protocol limit added, no other crate changed.
- 732 workspace tests pass; clippy, fmt, fuzz build and style gate clean; `cargo deny` red on RUSTSEC-2026-0724 alone. 200 of 200 session runs, 270 tests each, 1 to 64 threads. Planted 18, caught 18.
- Differences from the brief: `close_failed` asks only `has_begun()`, because an evicted connection has always begun; letting a stranger's open session go also releases its registration of 4.7 at once (rule 6, "closed from the request on"); `ESTABLISHED_QUEUE_CAPACITY` is `pub(crate)` for a test. CROSS_LANGUAGE_NETWORKING.md section 4 "Dropping the stream of a session that is still open" is read as strangers only, trusted sessions are unchanged.
- Not tested: the order "request, then free" in the stream's `Drop` rests on Rust running `Drop` before the fields are dropped.
- The TCP test uses the second way of item 32 and is not gated. It polls the task count every 10 ms with a limit of 20 s and takes about 10 s. On Windows it assumes that 48 KB fits the send buffer with no write pending; not verified, CI judges it.
- Every sentence of items 31, 32 ("Strangers", "Over real TCP") and 33 has a named test. New ones: `the_queue_blocks_after_16_records_of_a_stranger_and_64_of_a_trusted_device_and_loses_none` (`blocked_delivery_tests.rs`); the tests of `stranger_reset_tests.rs`, `stranger_place_tests.rs` and `reset_over_tcp_tests.rs`; `sixteen_sessions_fill_the_listener_queue_...`, `a_session_that_ends_while_waiting_keeps_its_place_...` and `a_refused_stranger_keeps_its_pending_place_until_its_socket_is_closed` (`stranger_tests.rs`). The others were there from WP-1.3j and WP-1.3l.

## Code review round 1 (wdt-code-reviewer, opus, 2026-12-28): REQUEST_CHANGES

One missing test, no defect found in the production code. All findings go to the engineer in one pass. Paths under `desktop/crates/wdt-session/src/`.

Blocking:

1. `stranger_tests.rs:302`: no test proves "a device whose trust was just removed closes without a reset" (rule 8, brief scope 1). `assert!(!trusted.socket.is_reset())` is always true there: `is_reset()` needs `is_gone()`, and the socket is still open in its 5 s wait. Two planted defects in the condition at `session_reader.rs:56` passed all 270 tests: also reset on `RefusedLocally(UntrustedPeer)`, and also reset when the standing is lost. Either could destroy the `transferCancel` of a removal, which D-89 point 2 protects. Fix: after reading the records, `sleep(FIVE_SECONDS + MILLISECOND)`, then assert `is_gone() && !is_reset()`; tried in a scratch copy, it passes on the real code and catches both. Better still, add a "removed during the session" case to the table in `stranger_reset_tests.rs`, which also covers the peer ending during the wait.

Non-blocking:

2. `session_inbound_stream.rs:36-39`: if the reader task panics, its `end` sender drops before the supervisor requests the abort (`session_supervisor.rs:26-28`). On a multi-thread runtime the consumer can then get the end and free the place just before the close request. Inferred from the code, not reproduced. Fix: on `Err`, call `close.request(CloseMode::Abort)` before clearing the permit.
3. `session_inbound_stream.rs:44-51`: the order "request, then free" is untested; moving the permit out first in `Drop` passed all 270 tests. A fake trust view that records `unknown_session_count()` when `close.request` asks for the standing would pin it.
4. `reset_over_tcp_tests.rs:93-96`: `BrokenPipe` is not a reset and is not expected from a read. Accept only `ConnectionReset` and `ConnectionAborted`.
5. `stranger_tests.rs:552` and `:563`: item 33 "the places are free again after each of these" is not asserted for the waiting successor or after the consumer goes away. Add `admits()` to both.
6. `stranger_place_tests.rs:75`: the string `way` should be an enum, like `PeerEnds`.
7. `stranger_reset_tests.rs:44-81`: `open_outgoing` largely repeats the initiator setup of `open_initiator`.

Judgements: `has_begun()` alone is right. The place is correct apart from finding 2; the order in `Drop` is guaranteed by Rust. Strangers only is the right reading of CROSS_LANGUAGE_NETWORKING.md. Releasing the registration of 4.7 early is correct. The TCP test proves the reset, has no fixed sleep that decides the result, and would fail visibly on Windows if 48 KB does not fit the send buffer. Items 31 to 33 hold except findings 1 and 5.

Checks run: 270 session tests, clippy on the workspace, fmt, style gate, `cargo deny` (all ok). Not rerun: workspace tests, fuzz build, 200 runs.

## Engineer round 2 summary (fixes of code review round 1, 2026-12-28)

- 1: case "removed during the session" in the table of `stranger_reset_tests.rs`; the assertion in `stranger_tests.rs` now follows the close. 2: a reader panic requests the abort before the permit is freed, provoked deterministically by a new test. 3: the order is pinned by an observer in a fake trust view. 4 and 6 as described. 5: asserts a test-only `pending_handshake_count()` in `connection_limits.rs`, because `admits()` would be true with the places still held. 7: shared `open_initiator_over`.
- Assertions that were true by construction, found and removed: an `Instant::now()` equality, a loopback address check in the TCP test, `|| number == 15`. Kept as a pin of the specification: `ESTABLISHED_QUEUE_CAPACITY == 16`.
- Planted defects of findings 1 (two), 2 and 3: all caught. The one for 3 first aborted the test process on a poisoned mutex; test fixed, planted again, fails cleanly.
- 50 of 50 session runs, 271 tests each. 733 workspace tests pass; clippy, fmt, fuzz build, style gate and `cargo deny` clean. Size 932 lines: 337 added and 68 deleted in 15 tracked files, 527 in 3 new files.

## Code review round 2, narrow confirmation (wdt-code-reviewer, opus, 2026-12-28): APPROVE

All seven findings fixed, no new ones. Five defects planted, five caught, the two of finding 1 by two tests each. The production change of finding 2: the consumer still gets `Failed(Unexpected)`, no abort on a normal end, no deadlock found, by reading. `pending_handshake_count()` and the observer are compiled for tests only. Checks run: 271 session tests, style gate, fmt, workspace clippy. Windows is for CI to judge.

## Security review round 1 (wdt-security-reviewer, opus, 2026-12-28): APPROVE

No blocking finding. The kernel memory hole (N1 of WP-1.3l) and B1 of the D-89 review are closed in this crate on every path traced. Non-blocking, tracked as FU-122:

- N1. `session_reader.rs:56`: the reset is set only when `run` returns normally. A reader that panics while draining, after the writer has ended its direction, closes a stranger's socket without a reset. By reading; no panic found that a peer can trigger. Fix: for a stranger, call `reset_when_closed()` before the drain.
- N2. `session_inbound_stream.rs:46-53`: `Drop` calls `LocalTrustView`. A trust view that panics on a poisoned lock during an unwind aborts the process, and dropping a session under a non-reentrant trust-store lock deadlocks. WP-1.6: recover poisoned locks, never drop a session or stream under that lock.
- N3. `record_codec.rs:14`: `open` briefly holds one 64 KiB buffer more than the memory row counts, so about 53.9 of 64 MiB (computed). For the WP-1.6 measurement.
- For WP-1.6, or B1 reopens: one task owns the stream and the record in work, and keeps the stream until that work has returned, blocking work included (a journal write in `spawn_blocking` that is cancelled by a timeout must not free the place); no second queue, no records kept after the end, at most 4 undecided offers. Test with item 34: journal hangs, consumer task cancelled, place still held.
- For the architect: ARCHITECTURE.md section 4, consumer duty 6, add "It lets a session go only when no work on its last record still runs, blocking work included." Name as accepted: while a consumer hangs, each newly shown token allows one more session, but the 0.28 MiB row counts one.

Measured (Linux, loopback, real TCP, one run per case, scratch copy): no socket of a stranger left in `/proc/net/tcp` in 8 of 8 cases; a trusted device kept a FIN-WAIT-1 socket with 0.71 MB, as accepted. Soak with 1,800 connections from 60 keys: at most 4 places in use, every counter, task and socket back to 0. Computed memory of strangers' sessions 5.04 MiB, matches the row. Process memory not measured. Checks: 271 session tests, fmt, style gate; not run: clippy, workspace tests, fuzz build, Windows.
