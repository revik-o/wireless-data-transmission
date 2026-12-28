# WP-1.3m reviews

## Engineer report summary (wdt-rust-engineer, 2026-12-28)

- All four scope items done, inside the cap: 259 added and 52 deleted in 12 tracked files, 508 lines in 3 new files. No protocol limit added, no other crate changed.
- 732 workspace tests pass; clippy, fmt, fuzz build and style gate clean; `cargo deny` red on RUSTSEC-2026-0724 alone. 200 of 200 session runs, 270 tests each, 1 to 64 threads. Planted 18, caught 18.
- Differences from the brief: `close_failed` asks only `has_begun()`, because an evicted connection has always begun; letting a stranger's open session go also releases its registration of 4.7 at once (rule 6, "closed from the request on"); `ESTABLISHED_QUEUE_CAPACITY` is `pub(crate)` for a test. CROSS_LANGUAGE_NETWORKING.md section 4 "Dropping the stream of a session that is still open" is read as strangers only, trusted sessions are unchanged.
- Not tested: the order "request, then free" in the stream's `Drop` rests on Rust running `Drop` before the fields are dropped.
- The TCP test uses the second way of item 32 and is not gated. It polls the task count every 10 ms with a limit of 20 s and takes about 10 s. On Windows it assumes that 48 KB fits the send buffer with no write pending; not verified, CI judges it.
- Every sentence of items 31, 32 ("Strangers", "Over real TCP") and 33 has a named test. New ones: `the_queue_blocks_after_16_records_of_a_stranger_and_64_of_a_trusted_device_and_loses_none` (`blocked_delivery_tests.rs`); the tests of `stranger_reset_tests.rs`, `stranger_place_tests.rs` and `reset_over_tcp_tests.rs`; `sixteen_sessions_fill_the_listener_queue_...`, `a_session_that_ends_while_waiting_keeps_its_place_...` and `a_refused_stranger_keeps_its_pending_place_until_its_socket_is_closed` (`stranger_tests.rs`). The others were there from WP-1.3j and WP-1.3l.
