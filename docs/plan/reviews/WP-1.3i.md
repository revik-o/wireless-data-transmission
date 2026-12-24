# Reviews: WP-1.3i

## Engineer report summary (wdt-rust-engineer, 2026-12-24)
- All six scope items done. A full queue is backpressure without a timeout; all watched events end a blocked session; withdrawn records are dropped (`record_withdrawal.rs`, `session_inbound_stream.rs`).
- API changes: `subscribe()` returns `SessionInboundStream`; phase Closed no longer waits for the consumer; dropping `SessionConnection` closes the session but keeps queued records, `close()` drops them.
- Vectors: messages 36 files, 378 cases; all 25 first-record cases also run through the real handshake and reader. Left for later: transfer machine cases, discovery parsing limits, `text/peer-text.json`.
- Planted defects 43 of 44; the survivor (`==` for `ct_eq` in PairingToken) changes timing only.
- 615 workspace tests, clippy, fmt, cargo deny, fuzz build and 22 unit tests, 60 s fuzz on two targets without findings, style gate pass.
- `subtle` 2.6.1 (BSD-3-Clause) becomes a direct dependency of wdt-protocol; it was already in the lock file and VERSION_BASELINE.
- Outside the brief's paths: one line in `desktop/fuzz/Cargo.lock`, needed by the `--locked` fuzz build. Accepted.
- Follow-ups named: the read loop polls frames before the binding and pairing deadlines, so a flood might delay them (older than this WP); `CallCommand`, `ClipboardItem` and `Record` still derive `Debug`.

## wdt-code-reviewer (opus), round 1: REQUEST_CHANGES
The blocked-delivery design is sound: own stress run of 900 rounds with revocation, identity reset, displacement and close against 6,000 records: 0 records after the event, 0 out of order, 0 hangs. Session tests 600 and more runs at 1 to 64 threads, 0 failures. Own planted defects 22 of 40 caught; 8 survivors have no real effect, the other 10 are B2 and N3 to N6.

Blocking:
- B1 `wdt-session/src/session_reader.rs:88-97`: the biased select polls `next_frame` before `closing_deadline_passed`, so a flood delays the binding deadline without bound (measured: a 30 s flood of 65 KB frames held an unbound session 30.8 s instead of 10 s). Older than this WP; breaks 4.3 in the select this WP rewrites. Poll `closing_deadline_passed` before the frame (tried: 10.004 s). `pairing_finished` starves too and moves up. Keep `writer_failed` after the frame, or readable last records are lost when the peer closes. Add a test; under a paused clock an explicit `Instant::now() >= deadline` check at the top of the loop should make it testable.
- B2 `session_reader.rs:150`: the test cover for "any record, Ping included, is a sign of life" (7.4 step 1) is gone, because `deliver` (line 262) also resets the time. Add a test with only Pings for more than 120 s.

Non-blocking, contract for WP-1.6 and WP-1.7:
- N1 `session_connection.rs:214`: neither way to close matches `closeSession graceful` ("after the queued records", 7.14). `send_message().await` then `close()`: the peer received 0 of 5 records, so a `transferCancel` before `close()` would be lost. Dropping the connection sends the queued records, but aborts with a full writer queue (8 of 72 arrived) and keeps the inbound queue. Pinned by the test `closing_a_session_skips_its_queued_records`.
- N2 `session_connection.rs:184`: `send_record` with a record that cannot be encoded returns Ok, then the writer aborts the session with `Failed(Unexpected)`. Section 6 wants it refused and reported to the caller.

Non-blocking, tests (each defect survived):
- N3 `session_reader.rs:196`: `DeliverAndClose` can drop the peer's final `pairingResult` unnoticed.
- N4 `session_connection.rs:192`: a refused message must not bind the session.
- N5 `session_reader.rs:246`: a dropped consumer is tested only with a full queue. `session_reader.rs:84`: silence restarting on every `set_activity` is not caught.
- N6 `record_withdrawal.rs:21`: order trust change before local close. Older, by reading: no drain at all, drain after a failure, untrusted error behind the writer queue, a Pong that finds the writer queue full.
- N7 `session_registry.rs:251,266,280,295`: `displaced().await` without a timeout hangs instead of failing.

Non-blocking, style:
- N8 `session_connection.rs:216`: the direct `PriorityClose::Finish` in `close()` looks redundant.
- N9 `control_message_codec.rs:47`: rename `decode_first_record_of_session` to `decode_first_record_of_responder`. `desktop/Cargo.toml:36`: `subtle` belongs after the `specta` lines.
