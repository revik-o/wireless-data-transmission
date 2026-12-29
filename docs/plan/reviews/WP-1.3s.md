# WP-1.3s reviews

## Engineer report summary (wdt-rust-engineer, 2026-12-29): done on Linux, not run on Windows

- Neither explanation is proven. The probe favours (a), a true yes: the same receiver with a buffer of 4,096 bytes held 12,288 and 8,189 bytes there, so "takes at most 4124" is no limit and 6,186 bytes can fit. No silent peer's acknowledged bytes grew after a quiet second.
- The test now decides by itself: at the moment our direction ends, on Windows, the peer's `BytesIn` minus our repeats must reach every byte written. A normal end while the peer lacks bytes fails, with all counters in the message. The old test is renamed `a_stranger_that_reads_nothing_gets_the_end_over_tcp_only_if_its_system_holds_every_byte`; on Linux it still demands the reset.
- New: `a_stranger_whose_system_cannot_hold_what_we_wrote_gets_a_reset_over_tcp`, one record of 60,000 bytes (Linux 16,000), precondition checked again after the wait.
- The counters of `wdt-tcp-acknowledgement` are public now, `BytesIn` added at offset 56, no new `unsafe`.
- 173 changed lines; session tests 20 of 20 (297); planted 4 of 4; clippy Linux and msvc, fmt, style gate clean.

## Code review round 1 (wdt-code-reviewer, opus, 2026-12-29): REQUEST_CHANGES

Blocking:
- `reset_over_tcp_tests.rs:88-101` cannot show an early yes: in the probe the peer's `BytesIn` equals our `BytesOut` in 82 of 85 lines, also with a full window, so the check repeats the yes and would print "ok" in case (b). Use the peer's `State` (offset 0, same call): a normal end is allowed only in `TCPSTATE_CLOSE_WAIT`, because TCP takes our end only after every byte before it.
- `windows_send_progress_query.rs:20`: the function with the `unsafe` block is public now; D-59 point 5 wants it private.

Non-blocking: `has_everything_acknowledged` as `pub(crate)`; the counters behind a `test-support` feature; one line to stderr so that a passing run shows its evidence.

Judgements: to allow a normal end when nothing is left with us is the rule of D-90 and no weakened test, once the state check is in. The test with one record of 60,000 bytes is sound and cannot pass without a reset; it catches only an early yes that is wrong by about 47,000 bytes. PROTOCOL.md section 5 rule 8 still says "always"; D-90 already plans the half sentence.

Directions: fix everything in one pass.

## Fix round 1 (wdt-rust-engineer, 2026-12-29)

- All five points done, 286 changed lines. New test `a_peer_has_our_end_only_once_every_byte_before_the_end_has_arrived` checks on Windows itself that the state cannot run ahead of the bytes. The guard in `wdt-crypto` covers the new `test-support` feature too.
- 20 repeats on Linux at machine load 50 to 76: 17 passed, 3 runs failed with 5 failed tests. Four show `Handshake(HandshakeDeadline)`; `an_identity_reset_during_the_tcp_connect_gets_no_session` did not print its outcome. Not repeated as a way to pass; logs kept in the scratchpad (`s13s/failed-run-{0,3,7}.log`).

## Code review round 2, narrow (wdt-code-reviewer, opus, 2026-12-29): APPROVE

- All findings of round 1 fixed. A normal end passes only in `TCPSTATE_CLOSE_WAIT`; a failed state read fails the test. One "ok" stays possible with an early yes: the peer's system took the rest before our close or within 500 ms; then nothing was left with us, as D-90 asks, and the evidence line shows it.
- The failed identity test: a session is impossible there, proven from the code (the generation check comes before message 3, the only Ok lies behind it). That the cause was the deadline under load is likely, not shown.
- Non-blocking, taken now: line 655 prints its outcome; ARCHITECTURE.md names `tcp_information` as the function with the `unsafe` block (architect); one set of 20 repeats on a quiet machine, fixed in advance.
- Known weakness: the 5 s handshake limits run on the real clock, so the TCP tests can fail on an overloaded machine (FU-131).

## Last items (wdt-rust-engineer, 2026-12-29)

- `loopback_tests.rs:655` prints its outcome (checked by the orchestrator in the diff). One set of 20 repeats, fixed in advance, no other build of ours: 20 of 20 passed, 298 tests each, load 3.67 to 11.14 at the start of a run. The outcome of the one identity test that failed under load 50 to 76 stays unproven.

## Security review (wdt-security-reviewer, 2026-12-29): APPROVE

- Production behaviour unchanged; D-59 point 5 holds; `test-support` reaches no shipped build and the guard is enough (planted in a normal dependency: caught).
- The renamed test is a fair reading of D-90. Explanation (b), modelled on Linux, makes six of ten tests in the file fail, the renamed one included.
- A green run does not prove that the yes was never early: read the "stranger evidence" line before (a) is written down. A green run does not close FU-129; the gate at H2 stays.
- Half sentence of D-90 for PROTOCOL.md section 5 rule 8 at the next revision.

## Windows run 52417711636 (e958740, 2026-12-29): green, explanation (a)

- `stranger evidence ReadsNothing: end;` we wrote 6,580 bytes in all; when our direction ended, the peer's system had received 6,580, nothing in flight, nothing repeated; after our socket was gone its state was 7 (CLOSE_WAIT). So the yes was true in this run, and the old test expected too much. The red run 52401782044 has the same sizes (6,186 bytes of records written and read), but it recorded no counters, so for that run (a) is an inference.
- `stranger evidence CannotHoldWhatWeWrite: reset;` 60,425 bytes written, 12,294 received, reset seen by the peer.
- The state test and the keepalive test of `wdt-tcp-acknowledgement` ran on Windows for the first time and passed.
- Not covered: lossy or selectively acknowledging peers on real Windows 11 (FU-129, gate at H2).
