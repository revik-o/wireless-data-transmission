# WP-1.3i: Rust follows the PROTOCOL revision "2026-12-23, FU-93" (D-82)

- Owner agent: wdt-rust-engineer
- Lane: B
- Path scope: `desktop/crates/wdt-protocol/`, `desktop/crates/wdt-session/`, `desktop/Cargo.toml` and `desktop/Cargo.lock` (only if `subtle` must become a direct dependency)
- Tags: protocol, security, reliability
- Depends on: WP-1.2l

## Scope (D-82; PROTOCOL.md 4.3, 5, 6.2, 8, 10; `docs/plan/reviews/WP-1.3h.md` A1, A2, S4)

1. `session_reader.rs`, `deliver`: a full inbound queue (64) is backpressure. Drop the 60 s timeout. While blocked, the own Pings go on, so the peer sees a live session; a Ping of the peer behind the full queue gets its Pong only when it is read (PROTOCOL.md section 5). The own silence timeout pauses and restarts afterwards. The reader still notices trust change, displacement, binding and pairing deadlines, writer failure and local close. Queued records are dropped after a trust change or displacement.
2. `read_device_hello`: a malformed `error` from the responder is a refusal with `InternalError`; `decode_first_record_of_session` accepts the responder's `error`. The 4,096 byte limit covers each side's first record, `error` included, before parsing; a later `deviceHello` is an ordinary message.
3. `encode` checks the cross-field rules and returns a local encoding error that cannot be mistaken for a peer fault.
4. `PairingToken` compares with `subtle` (D-06 rule 7).
5. `phone_message.rs`, `call_state_changed.rs`, `control_message.rs`: a redacting `Debug`; no phone number, name or message text, with tests.
6. Vector suites cover the new cases of WP-1.2l that concern `wdt-protocol` and `wdt-session`; those of the transfer machine and the peer text table wait for their WPs and are named in the report.

## Tests

The session tests of section 11 item 31, through the real reader with a paused clock: own Pings still sent with the queue full, and a peer's Ping behind the full queue answered once it is read; no session loss after more than 60 s of backpressure; each watched event ends or closes a blocked session at its own deadline (S4: 10 s binding deadline); no queued record delivered after a trust change. One planted defect per rule, caught of planted.

## Acceptance

`cd desktop && cargo test --workspace && cargo clippy --workspace --all-targets -- -D warnings && cargo fmt --all --check && cargo deny --locked check`; in `desktop/fuzz` build, clippy and unit tests; style gate clean on `desktop`. Report under 20 lines.

## Amendment 1 (2026-12-24, after review round 1)

- Fix B1, B2, N2 to N9 and R1 to R5, R7 of `docs/plan/reviews/WP-1.3i.md` in one pass. N1 (graceful close) is FU-97, R6 is FU-95.
- Order of the reader: revocation, displacement and local close, then the deadlines and the end of pairing, then frames; after a writer failure read on for at most 5 s.
- The two probes of R1 become tests. `trust, remove, trust again` during one session ends it as well.
- The renamed function of N9 may change callers in `desktop/fuzz/fuzz_targets/`.
