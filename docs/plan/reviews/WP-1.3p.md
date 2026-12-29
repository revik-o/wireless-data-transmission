# WP-1.3p reviews

## Engineer report summary (wdt-rust-engineer, 2026-12-29): points 1 to 6 and 8 complete, point 7 partial

- 1,389 changed lines (1,210 added, 179 removed) in 30 files. Cut accepted by the orchestrator: the harness with the device as initiator (picked device, the harness as responder peer, about 250 to 300 lines) moves to WP-1.3t.
- Built: one exchange for each session, the start consumes the seed; the order of the three messages; lines a to d; rates (trusted devices outside the 10); own key in both roles; 4.7; `PairingAdmission`; handshake limits by configuration, the default is the protocol's values.
- Beyond the brief: `PairingAdmission::withdraw_expected_crossing_request`; a `pairingRequest` on a transfer-bound session is no longer counted (still `unexpectedMessage`).
- Cases played and waiting, both asserted: own-key 6+0; exchange 3+25; order 14+10; place 11+34; crossing 0+16; `pairing.json` stays at 21. Played means it passes with the fake application of the harness; the place itself is not checked. Decided by the session but not played: exchange 2, 3, 26, 27; order 21, 22; crossing 12, 13.
- Until WP-1.3q: no production `PairingAdmission`, so no pause and no joining of crossing starts; no pairing place, timers of an attempt, notice or order of `pairingConfirmation`; a peer can open attempts up to the rate and connection limits.
- Planted defects 15 of 15 caught. `cargo test --workspace` 800 passed, 0 failed, 0 ignored, before a last edit of `code_exchange_tests.rs` only. 20 of 20 session runs (320 tests each), the machine was not fully quiet (load 6 to 22 on 16 CPUs). clippy Linux workspace clean; msvc only for wdt-session, wdt-crypto and wdt-protocol, the workspace run stops in the build scripts of `libsqlite3-sys` and `wdt-desktop`. fmt, deny, fuzz build, style gate clean. Windows tests not run.
- Failure on record: at load 60.85 three new tests in `code_exchange_tests` failed with `HandshakeDeadline` (5 s, real clock); they now have the long limit.
- Proposed for ARCHITECTURE.md section 4: the session tells `PairingAdmission` to withdraw the expected crossing request when it queues the own `sasNonce` of a pairing session.

## Code review round 1 (wdt-code-reviewer, opus, 2026-12-29): REQUEST_CHANGES

No wrong behaviour in the receive path. Blocking:

- C1 `pairing_admission.rs:5`, `session_connection.rs:765-775`: `withdraw_expected_crossing_request` does not close the race (claim true, then the own `sasNonce` is queued: one start, two codes), is keyed by fingerprint, runs also when `advance` was false, and runs under the read lock of the close signal (possible deadlock, by reading). Remove it with its call and test.
- C2 `code_exchange_tests.rs`: the race of 1,000 rounds does not race; a planted non-atomic take passed 40 of 40 runs. OS threads with a std barrier caught it. A fresh `SessionBinding` for each round makes `hold_exchange_seed_again` unnecessary.
- C3 `trust_scenario_vectors.rs:41-54`: waiting cases with the device as responder. Play exchange 16, 17, 26 (6+22, about 10 harness lines). Order 2, 21, 22 need only `cancelPairing` in the fake application: play them or name them in WP-1.3t.

Non-blocking: N1 no test for the uncounted `pairingRequest` on a transfer-bound session (the reading is right); an offer on a pairing-bound session still counts, the spec is silent. N2 `responder_handshake.rs:101` "counts as an unknown device" without a test. N3 `session_connection.rs:722` start after lost trust without a test. N4 `session_binding.rs:123` `Unbound` check redundant. N5 `session_connection.rs:741` every sent control message is decoded again. N6 `session_connection.rs:767` the result of `advance` for own messages is dropped. N7 `loopback_tests.rs:54, 747, 788, 792, 1022-1053` waits of 5 to 10 s, check the real clock ones (FU-131).

For the brief of WP-1.3q: (a) a delivered request does not say whether line c or the ordinary path let it in; (b) a nonce judged before the own `pairingResult` can be delivered after it when the inbound queue is full; (c) a start can return `NoCodeExchange` before the service has read the peer's `pairingResult`; (d) before it sends `sasNonce` the service ends the expectation in one step under its own lock, and when the request was already claimed it sends no nonce and joins.

Checked without a finding: failed start, refused states, order and first value in both roles, QR on both sides, lines a to d, one counter, trusted outside the 10, own key, 4.7, the long handshake limit only under `cfg(test)`. All 113 cases of the four files run: 28 pass, 85 fail as listed. 320 + 48 + 3 passed, clippy, fmt and style gate clean. Planted 7, caught 2, the five others are the findings above.

## Security review (wdt-security-reviewer, opus, 2026-12-29): REQUEST_CHANGES only because C1 to C3 are open

No second security round when the fix pass touches only C1 to C3, N1 to N7 and S1.

- C1: the removal is safe and two questions are enough; only the pairing service can make "claim or own nonce" one step. Item (d) above is WRONG for the device that goes on with its own attempt, see demand 1. The sentence about the withdrawal for ARCHITECTURE.md is dropped. The planted defect "crossing answer true after the own `sasNonce`" moves to WP-1.3q.
- S1: keep the `Unbound` check of N4: the public `send_record` notes a `pairingRequest` without binding the session, and it skips the recording of a `pairingResult` on a token session. Make it crate-private for control messages or give it the path of `send_message`.
- S2: the claim is used up before `bind` can fail (a displaced session delivers nothing, the expectation is gone). Only the holder of the picked key can cause it; demand 3 covers it.
- S3 on N6: dropping the result of `advance` is acceptable, the types of `wdt-crypto` are consumed.
- Checked without a finding: rotating keys, trusted devices outside the total, token session before rate and claim, no second exchange or value, constant-time token comparison, removed device, own key also against an identity reset, redaction, no panic on remote input. 320 + 48 passed.
- Until WP-1.3q (nothing in a shipped app, only tests build a `SessionContext`): four strangers that send one `pairingRequest` and then only ping hold all four stranger places without end; attempts up to the rate without a pause; repeated `pairingResult` and `pairingConfirmation` are delivered.

Demands for WP-1.3q (besides (a) to (c) above; they replace (d)):

1. One state for each start under one lock: expected, claimed, nonce committed, given up. `claim` and "may I send `sasNonce`" are both transitions of it. Not claimed: commit the nonce, then send; every later claim is false, also when the send fails. Claimed: decide by 4.8 rule 1. The device that gives up its own attempt never sends a nonce there. The one that goes on answers `duplicateSession`, starts no exchange on the other session, and sends its one nonce.
2. "Own `pairingRequest` sent" is a transition under the same lock. After a claim that came first it is not sent. An own session that ended or got `duplicateSession` never sends a nonce.
3. A claim is not a delivery. The wait for the claimed request has the 10 s crossing timer. With two requests of one device, join at most one, the first delivered; the other gets the ordinary checks (`busy`).
4. The lock is never held across an await or a call into the session layer. `PairingAdmission` runs on the reader task.
5. A 120 s pairing timer for every session bound to pairing, in both roles, which closes the session. Test: four strangers that only ping lose their places.
6. Check the pause again, under the lock, when a delivered request would start an exchange. A claimed request whose start the user has cancelled is judged as an ordinary one.
7. `SasInitiator::accept_commitment` draws the nonce, so its failure comes after `start_sas_exchange` and does not close the session. The service closes it and sends nothing more.
8. The service drops `SasInitiator`, `SasAwaitingReveal`, `SasResponder` and the code at the end of the attempt or session.
9. Check the state of the attempt before using a delivered `sasNonce`. Nothing is revealed or shown after an own result, a cancel or a lost place. A second result or confirmation of the peer changes nothing.
10. Tests: both fingerprint orders of a crossing, each with claim first and nonce first, at most one code for each start; a race on OS threads; a hostile device that sends `duplicateSession` before and after the nonce.

For wdt-architect: ARCHITECTURE.md section 4: the service makes claim and nonce one step, a claim does not promise a delivery, the answer depends on which attempt goes on. PROTOCOL.md section 8: an offer on a pairing-bound session is `unexpectedMessage` and does not count (the same reading as a `pairingRequest` on a transfer-bound session); implemented so in this fix pass, to be confirmed.

## Engineer, fix pass (2026-12-29)

- All findings handled; 1,557 changed lines, 31 files. C1 removed with call and test. C2 two OS threads over 1,000 fresh bindings with one std barrier; the planted non-atomic take is caught in 98 of 100 runs (load 8) and 94 of 100 (load 48). C3 exchange 16, 17, 26 and order 2, 21, 22 are played.
- N1 both cases tested, an offer on a pairing-bound session is not counted any more. N2, N3 tests added. N4 check kept. N5 no second decoding in `send_message`. S1 `send_record` and `send_message` share one private path; `send_record` stays public. N7 real-clock waits made long, except the 500 ms "never binds loopback", the 2.5 s bind retries and the 3 s eviction reset (it must stay under the product's 5 s).
- Cases played and waiting: own-key 6+0, exchange 6+22, order 17+7, place 11+34, crossing 0+16. For WP-1.3t: order 1, 10 to 14, 17 wait; decided by the session and not played: exchange 2, 3, 27, crossing 12, 13.
- Planted 10 of 10. No planted proof for exchange 16 and 17, order 22 alone, and N7.
- `cargo test --workspace` 804 passed, 0 failed, 0 ignored after the last edit; 20 of 20 session runs (324 tests each, load 6 to 74); clippy Linux workspace, msvc for three crates, fmt, deny, fuzz build and style gate clean. Windows tests not run.

## Code review, confirmation (wdt-code-reviewer, opus, 2026-12-29): REQUEST_CHANGES, one small blocker

- N7 `loopback_tests.rs:53-55`: `next_inbound` went from 10 s to `TCP_WAIT` (120 s) and also serves the paused-clock tests, where that wait is part of the assertion (60 s idle limit of a transferring session, 10 s binding deadline, 60 s write stall). Keep 10 s there and use a separate helper with `TCP_WAIT` in the real-clock TCP tests. No further round when only that helper changes.
- Non-blocking: `session_connection.rs:275`: no test sends an own `pairingResult` on a token session through `send_record`.
- Confirmed: C1 to C3 (the race test at 94 to 98 % is good enough: right code always passes), N1 to N5, S1, the rates, the harness. 324 + 48 + 3 passed at load 43.

## Last fix, confirmation by the orchestrator from the diff (2026-12-29): APPROVE

- Only `loopback_tests.rs` and `session_end_tests.rs` changed. `next_inbound` waits 10 s again, the real-clock TCP tests use `next_inbound_over_tcp`. New test: an own `pairingResult` sent with `send_record` on a token session is recorded. Both planted defects caught.
- `cargo test --workspace` 805 passed, 0 failed, 0 ignored; 20 of 20 session runs (325 tests each, load 5 to 76); clippy Linux workspace and msvc for wdt-session, fmt, style gate clean. 1,596 changed lines.
