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
