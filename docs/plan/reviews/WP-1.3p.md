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
