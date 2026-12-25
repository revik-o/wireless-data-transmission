# WP-1.3j reviews

## Engineer report summary (wdt-rust-engineer, 2026-12-25)

- All six scope items done; no conflict between the current text, the brief and D-83. 1,235 lines added, 311 deleted (about 70 percent tests), over the 1,000 line hard stop of the brief, measured too late; accepted by the orchestrator, because it is under the 1,500 line rule and nothing is left.
- `close_gracefully()` and `abort()` replace `close()`; `is_trust_removed()` is new; dropping the connection is a graceful close that keeps received records; three new `ProtocolTimeouts` constants.
- Bug found and fixed: a newer session that registered right after a graceful close turned it into an abort and lost the `transferCancel`; close, abort and drop now leave the registry at once (section 5 rule 6).
- Replaced tests: `closing_a_session_skips_its_queued_records` (a graceful close now writes the queue, abort drops it); `a_peer_that_closes_and_does_not_read_holds...five_seconds` (the queue is dropped at once); `the_five_seconds...cover_all_queued_records_together` (5 s each, 30 s total). Others only adapted to new names and builders.
- Planted 52 defects, 49 caught; three survivors judged equivalent: "revocation cannot replace a graceful close" (the writer checks trust itself), "peer close keeps the queue" (the drain reads the end again and cuts), "lost notification not compared" (a lagged channel still delivers later events, which compare).
- Workspace 699 tests pass; session tests 200 of 200 runs (237 each) with 1 to 64 threads; clippy, fmt, cargo deny, fuzz build and style gate clean.
- O1: `close_gracefully` takes no error argument; only the session layer's own errors skip the queue, a consumer's `error` goes through `send_message` and waits for room. Default: keep, unless D-83 means consumer errors too.
- O2: the text is silent on `abort()` after a revocation close began; it cuts the closing records. After the own end, `abort()` does not shorten the 5 s wait for the peer. Default: keep.

Orchestrator rerun: 699 workspace tests pass, clippy, fmt and style gate clean, changed paths match the report.

## wdt-code-reviewer (opus), round 1: REQUEST_CHANGES (one defect, one missing test; the design is sound)

Run in a scratch copy: 237 session tests, 19 own defects (12 caught), probes with a paused clock and 300 multi-thread rounds. Handshake, listener and registry were only read. Paths under `desktop/crates/wdt-session/src/`.

Blocking:

1. `session_writer.rs:78`: a graceful close can hang forever. Scenario: the queue is full and a consumer holds a pinned `send_record` future. The peer takes one record, so tokio grants the free place to that future. The consumer then calls `close_gracefully()` without polling the future again, for example in another `select!` branch. `commands.recv().await` waits for the outstanding permit without a limit and without watching the close mode. Measured: both tasks and the socket are alive after 3,600 s, also after a later `abort()`. Breaks section 5 rule 3, the abort row and brief item 2. Fix, tried: send into the reserved room while holding the `CloseSignal` state borrow (`while_open(|| room.send(record))`, replacing lines 191-194 of `session_connection.rs`), and use `try_recv()` in `close_down`; then no send can succeed after the request and an empty queue is final. All 237 tests and the probes pass. Add the scenario as a test, with a later `abort()` as a second case.
2. `close_signal.rs:68-71`, test at `closing_tests.rs:488`: the 4.3 condition "whose close was not requested before" is not proven. Making `is_transfer_cancel_due` always true survives all 237 tests, because the test waits 1 s, when the reader no longer watches trust. Fix: a test with `close_gracefully()` and then `remove_device()` in the same instant on a bound control session; only `untrustedPeer` may be written.

Non-blocking:

3. `session_connection.rs:79-109`, `close_signal.rs:73-78`: a session refused at registration loses its `limitExceeded` if the owner closes or drops it before the reader first runs (`Graceful(None)` is stored first, the later `Graceful(error)` has equal rank). Reproduced; breaks 4.7 and the graceful row. Suggested, not tried: request `Graceful(error)` in `start` when `refusal` is set. A `duplicateSession` followed at once by an owner close has the same shape (read only).
4. `session_writer.rs:79-82`: the Graceful arm writes the revocation records itself, two paths for one rule. Request `CloseMode::revocation()` and continue the loop, as line 53 does; the engineer's first survivor should then become catchable.
5. `close_signal.rs:25-29, 67-72`: `merge` overwrites whatever `is_transfer_cancel_due` the caller passes. Let callers pass a mode without the flag, keep the flag in `CloseState`.
6. `session_writer.rs:79`: no test covers trust removed while the last record is being written with an empty queue; skipping the check survives.
7. `record_withdrawal.rs:15-26`: a removal followed in the same instant by a replacing registration ends as `Superseded`, so `transferCancel` and `untrustedPeer` are not written. Older than this WP; a removed peer can hardly register.
8. `local_trust_view.rs`: `TrustRevocation::applies_to` has no caller outside its tests.
9. `session_reader.rs:158`, read only, older than this WP: if the writer task panics, the reader waits on while the peer keeps pinging. Sends are refused, and an owner close still ends it.

- O1: the text supports the engineer; in 7.14 a consumer's `error` is a `sendControlMessage`, an ordinary queued record. For the WP-1.6 brief: `send_message` can wait up to the 60 s write stall, so the driver must not block its input loop on it, and a close during that wait refuses the message. One sentence in D-83 settles it (FU-112).
- O2: keep. For WP-1.6: when a removal makes the driver abort its data sessions, their `untrustedPeer` may be cut; the control session still carries it.
- The three survivors are equivalent; the replaced tests are justified and none is loosened.

Orchestrator direction: the engineer fixes 1 to 6 and 8 in one pass; 7 is accepted and recorded here; 9 is fixed only if it is a few lines, otherwise it becomes a follow-up.

## Engineer round 2 summary (wdt-rust-engineer, 2026-12-25)

- Findings 1 to 6 and 8 fixed, each with a test; 7 accepted, 9 left (needs two reader paths, a failure kind and a panicking-sink test). Finding 1 with the reviewer's fix (`CloseSignal::while_open` and `try_recv`), plain and with a later `abort()`; both tests failed before the fix.
- Same shape as finding 3 found and fixed for a replaced session: `a_replaced_session_stays_aborted_although_its_owner_closes_before_the_reader_runs`.
- Relatives of finding 1: no other wait without a limit in the writer, the reader or `close_down`. Outside them: `SessionListener`'s `established.send` waits for its consumer (read only). The reader's `try_send` for a Pong or a reply skips `while_open`: a thread race could queue one after the request; no hang.
- Planted 59, caught 55, 3 survive: `peer close keeps the queue` and `lost notification not compared` (equivalent), and `send not guarded by the open check` (a thread race only, so `while_open` in `send_record` is not proven by a test). The first survivor of round 1 now makes the full suite hang (a busy loop); its unit test alone fails at once.
- 704 workspace tests pass; session tests 200 of 200 runs (242 each) with 1 to 64 threads; clippy, fmt, cargo deny, fuzz build and style gate clean. Size 1,414 added, 337 deleted (test files 891 and 112).

Orchestrator rerun of round 2: 704 workspace tests pass, clippy, fmt and style gate clean, changed paths match.

## wdt-code-reviewer (opus), round 2 (narrow): APPROVE

Findings 1 to 6 and 8 fixed; probes repeated on the new code (0 tasks left in all four close cases). By reading: `while_open` cannot deadlock and loses no accepted record; the reader's `try_send` for a Pong or a reply is harmless, because the queue is closed before the first `try_recv`; no busy loop is reachable; the replaced-session fix matches the abort row. 242 session tests in 12 runs pass.

Non-blocking:

- `close_signal.rs`, `graceful_mode_now`: removing the arm `Some(CloseMode::Abort) => CloseMode::Abort` survives all tests; it matters only for accepted finding 7.
- Optional unit test for the `while_open` guard: a `request` from a second thread must not return while the action runs.
- One unexplained timeout: with the defect "early refusal removed" planted, one `cargo test` run, build included, passed a 180 s limit; no output was kept. 12 of 12 further runs with that defect failed cleanly in 13 to 15 s, 12 of 12 runs of the shipped code passed in 14 to 16 s. No sign that the shipped code hangs; watch CI for it.

## wdt-security-reviewer (opus), round 1: APPROVE

Run: 6 own probes in a scratch copy and the S1 probe on HEAD. Not run: the workspace suite, cargo deny, Windows, planted defects. No blocking finding.

- S1, made worse by this change: `session_reader.rs:47-51`, `session_connection.rs:241-249`. Closing sessions count toward no limit, and one can be held about 6 times longer (30 + 5 s at worst). A stranger (visibility "everyone") floods Pings without reading, gets `rateLimited`, then takes a little every 4 s: 50 such sessions kept 100 tasks alive for 29.5 s (4.5 s on HEAD) while the unknown-session count and the registry showed 0. Bound: 10 connections per 10 s for each address, so about 35 closing sessions for each address (computed); no total. Follow-up, text first: a cap on closing sessions in total and for each address, with an abort above it; or 5 s for all writing to unknown devices. Do not hold the admission permit longer, because that lets strangers block the 4 slots.
- S2, there before: `session_writer.rs:87-112`. A removal drops our queue, not what the kernel already holds: a peer that resumed reading right after its removal still got 2.8 MB, then the closing record. Say so in section 10; consider `TCP_NOTSENT_LOWAT` in `tcp_socket_options.rs`.
- S3, there before: `record_withdrawal.rs:14-18` (finding 7), acceptable until WP-1.6. The WP-1.6 brief needs a test: on `Superseded`, ask `is_trust_removed()` and compare the revocation count before moving a transfer to the new session.
- S4, there before: FU-113, acceptable until WP-1.6; no peer input found that panics the writer (read).
- Holds: revocation (28 cases and 400 rounds on 4 threads: at most the one record being written went out, 0 delivered), presence (no message 3 to a peer not paired at that moment), the bounds of each session, the registry, secrets on every close path. An outgoing attempt refused for trust ends with FIN, a wrong key with a reset; only the holder of the expected key sees the FIN.
- For the architect: (a) section 8 needs a limit on closing sessions; (b) section 10 "drops what is queued for it at once" should except bytes already given to the operating system. WP-1.4c needs both.
