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
