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

## wdt-security-reviewer (opus), round 1: REQUEST_CHANGES (R1; the Kotlin fixes S1 to S4 and S9 of WP-1.4a2 are APPROVED, verified on the built classes)
WS = `desktop/crates/wdt-session/src`, WP = `desktop/crates/wdt-protocol/src`. Probes `probe_*` at the end of `~/.cache/wdt-wp13i/security-review/repo/desktop/crates/wdt-session/src/blocked_delivery_tests.rs`.

Blocking:
- R1 (verified) WS/session_standing.rs:16, WS/record_withdrawal.rs:64-65: `is_lost` compares with the standing at admission. If an unknown peer became trusted during its session and is then removed, `is_lost` stays false and only the broadcast tells. (a) 5 of 5 queued records were handed out after `remove_device`. (b) if the broadcast lags, the revocation is lost: the session was still registered 60 s later and records kept arriving (older than this WP, against 4.3). Make revocation readable synchronously, for example a revocation count per fingerprint in `LocalTrustView`, stored at admission and compared in `is_lost` (covers remove and trust again). Both probes become tests. Ending the session on every lag is no fix. No full re-review if both tests fail without the fix.

Non-blocking:
- R2 (verified) WS/session_reader.rs:98: after B1, `writer_failed` can still starve: with the writer dead, a flood kept the session registered for 80 and 90 s. After a writer failure read on for a fixed short time (5 s), then end; the last readable records survive.
- R3 (verified) WS/session_reader.rs:47: `Ended` reaches the consumer only after the drain, 5 s after a revocation. Send the end reason before draining.
- R4 (verified) WS/session_writer.rs:115: a write in progress ignores `PriorityClose`; a peer that stops reading keeps the writer task and socket for up to 60 s while its slot is free. Give a pending write a short limit once a close is requested.
- R5 (by reading) WS/handshake_channel.rs:100: a first frame up to 65,535 bytes is read and decrypted before the 4,096 check. Cap the frame at 4,096 plus record type and tag; the outcome stays `protocolViolation`.
- R6 (by reading) Kotlin `ControlMessage.kt:19`: `PairingRequest` equality compares bytes with an early exit; no production caller, stays in FU-95.
- R7 redact `Debug` of `Record` and `DataSegment` (WP/record.rs:10, data_segment.rs:3) to type, indexes and length, and of the text types themselves (utf8_bounded_text.rs:5, code_point_bounded_text.rs:5, contact_photo_base64.rs:5), which covers `CallCommand`, `ClipboardItem`, offers and `detail`. Check the paths in `ManifestEntry`.

Duties of the consumer (WP-1.6, WP-1.7): take one record at a time without an own buffer; check trust again right before each lasting effect (journal commit, publish, clipboard, trust store); listen to trust changes itself; run the 120 s offer timer and the SAS timer itself; never wait for the peer or the user without an own timer. The trust store changes before it broadcasts.
Limits hold: 8 sessions per peer, 4 unknown; about 4.2 MB queued per session, 34 MB per trusted peer, 17 MB for all unknown devices. N1 matters for security too: settle it before WP-1.6.

## Fix round 1 (engineer, 2026-12-24)
- Done: B1, B2, N2 to N9, R1 to R5, R7. Left as planned: N1 (FU-97), R6 (FU-95).
- R1: `LocalTrustView::revocation_count`; implementors raise it atomically with the removal, before broadcasting. Both probes and trust, remove, trust again are tests.
- R2: after a writer failure reading goes on for at most 5 s; a blocked delivery still ends at once (section 11 item 31). R4: once a close is requested, writing gets 5 s in total, so queued records on a very slow link can be cut.
- Planted defects 84 of 85 caught (survivor: `==` for `ct_eq`, timing only). Session tests 201 runs at 4 to 64 threads, 0 failures. Fuzz build, 22 unit tests, 60 s on two targets: 0 findings.
- Orchestrator rerun: 651 workspace tests passed, 0 failed, 0 ignored; clippy, fmt, cargo deny, style gate clean.

## wdt-code-reviewer (opus), round 2: APPROVE
All 10 real gaps from round 1 now fail a test without hanging. Same flood: 10.003 s. Race stress 300 rounds, 0 records after the event, 0 out of order, 0 hangs. New planted defects 18 of 25 caught; survivors T1, T2 and five without real effect.

Non-blocking; C1 and T1 to T4 are fixed before the commit:
- C1 (verified) `initiator_handshake.rs:78,96`: outgoing sessions still have a window. A trusted peer removed after `connect()` starts but before message 2 gets a FullTrust presence session. Removed during the TCP connect: never seen, because `subscribe_revocations` runs only after the connect. Removed during the handshake: missed when the broadcast lags. Take the count for `ExpectedPeer::Fingerprint` and the subscription before connecting, or refuse an outgoing `presence` or `transferData` session when the standing is Unknown at message 2.
- C2 `local_trust_view.rs:36`: duties of the trust store: the revocation count outlives the entry, never falls, rises in the same step as the removal and before the broadcast, and does not change when trust is raised. A count inside the entry would break it. (FU-98)
- R4 is acceptable until FU-97: the 5 s cover the whole queue (about 4 MB), so links below about 7 Mbit/s are cut; at 2.4 Mbit/s 27 of 60 segments arrived and the last record, also a `duplicateSession` error, was lost. No verified data is lost. PROTOCOL section 8 knows only the 60 s write stall. (FU-97)
- T1 `session_writer.rs:115`: restarting the 5 s for each record survives.
- T2 `session_reader.rs:145`: `max_by_key` instead of `min_by_key` survives; no test has a writer failure and a closing deadline at once.
- T3 `loopback_tests.rs:48`: `next_inbound` waits 300 s of real time in the TCP tests; use about 10 s.
- T4 `session_reader.rs:88`: the deadline half of the check at the top of the loop is redundant.

## Fix round 2 (engineer, 2026-12-24)
C1 (`trust_observation.rs`: subscription, identity generation and revocation count are taken before the connect; also refuses after an identity reset during the connect) and T1 to T4 done. Planted defects 8 of 8 caught. `ExpectedPeer::Unverified` (pairing only) has no count before message 2; only the subscription covers it.
Orchestrator rerun on the final state: 660 workspace tests passed, 0 failed, 0 ignored; clippy, fmt, cargo deny, fuzz crate clippy and fmt, style gate and vector check clean.

## wdt-security-reviewer (opus), round 2: APPROVE
R1 to R5 and R7 fixed, verified with own probes; C1 by the engineer's tests, which the reviewer read and ran. `ExpectedPeer::Unverified` is enough: a removed peer gets at most an unknown `control` session.

Non-blocking, recorded as FU-99 (verified): `initiator_handshake.rs`: a device removed after the caller decides to connect but before `TrustObservation::starting_now` still gets an outgoing `presence` session with FullTrust. Before message 3, refuse `presence` with `RefusedLocally(UntrustedPeer)` unless the standing is `TrustedByPairing`, plus a test. Leave `transferData` alone. Only tests use `SessionConnector` today.
