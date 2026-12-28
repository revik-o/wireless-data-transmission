# WP-1.3l reviews

## Engineer report summary (wdt-rust-engineer, 2026-12-25)

Stopped at the size cap: about 1,130 lines (222 added and 130 deleted in tracked files, 778 in 6 new files) against a hard stop of 800, measured too late for the second time. Accepted by the orchestrator, not split: it is under the 1,500 line rule, the code and tests are written, and items 2 and 3 share its files. Missing at that point: the planted defects and the 200 session runs; the engineer was sent back for both before the review.

- Item 1: `ConnectionLimits` owns the places, `closing_stranger.rs`; the eviction ends the writer, the reader's drain and a refusal. Tests in `stranger_tests.rs`. No test for a reader panic while a place is held.
- Item 2: `session_supervisor.rs` joins both tasks; a panic gives `Ended(Failed(Unexpected))` at once. A session now has 3 tasks.
- Item 3: the listener's hand-over was not bounded. The queue holds 16; after that every accept task waited with its connection, while ended sessions freed their slots. Changed to `try_send`: a connection that finds the queue full is closed gracefully.
- The paused-clock tests model a reset in memory (`observed_transport.rs`); the kernel part is one real TCP test in `abortable_source.rs`; no end-to-end TCP eviction test.
- Choices for the reviewers: (a) a first close request that is an abort or follows the peer's end takes no place, because the socket closes at once; (b) version and busy refusals come before the responder check and do not count, their 5 s drain holds a pending-handshake permit; (c) a slow consumer now loses sessions beyond 16.
- 717 workspace tests pass; clippy, fmt, cargo deny, fuzz build and style gate clean.

## Engineer round 2 summary (proofs, 2026-12-25)

- Planted 33, caught 31. Two survivors judged equivalent: `evicted writer ends its direction only` (the reader resets the socket anyway) and `outgoing sessions count` (an outgoing session's scope is always FullTrust, so the role check is redundant). The first pass also let two others through; `of_nine_strangers_that_take_their_last_records_slowly...` now also closes by removal and catches both.
- New tests: reader panic with a place held (path "readerPanic" in `a_place_is_free_again_on_every_path_that_closes_the_socket`); `the_ninth_closing_stranger_resets_the_first_one_over_tcp` in `loopback_tests.rs` (first and ninth are real sessions, the seven places between are taken from `ConnectionLimits`).
- 200 of 200 session runs, 256 tests each, 1 to 64 threads.
- Choice (c): a trusted peer's session can be lost when 16 sessions wait for the consumer. The peer completes the handshake and `deviceHello`, then sees the stream end without an error record; anything it had sent is never processed; a token pairing session would be lost the same way.
- 718 workspace tests pass; clippy, fmt, cargo deny, fuzz build and style gate clean. Size 294 added, 136 deleted in 15 tracked files, 797 lines in 6 new files.

## Code review round 1 (wdt-code-reviewer, 2026-12-28): REQUEST_CHANGES

The D-88 limit itself is right. All findings below go to the engineer in one pass.

Blocking:

1. `incoming_connection.rs:37-40`: `try_send` on a full queue destroys more than the new connection. `SessionConnection::start` registers the session first, so it supersedes the peer's existing session, and only then is it dropped. Reproduced in a scratch copy: a trusted peer with a healthy `presence` session, already taken by the consumer, lost it to its second connection, which was then dropped without an `error`; the peer had no session left. Ended sessions still occupy queue places, so strangers can fill the queue behind a slow consumer. Fix: hold the pending-handshake permit until the hand-over, `let _ = self.established.send(connection).await; drop(self.permit);`, and remove the earlier `drop(self.permit)`. Then at most 16 queued plus 16 waiting sessions are held, and further connections are closed at accept, before they displace anything. In the scratch copy 256 of 257 tests passed with it; the one failure, `a_session_that_no_consumer_takes_from_the_full_listener_queue_is_closed`, asserts the old behaviour. Replace it with a test that asserts: waiting sessions survive and are delivered, the fifth pending connection from one address is refused, a dropped receiver ends the waiting ones.
2. `abortable_source.rs:54-57` and `loopback_tests.rs:721-728`: both new TCP tests are Linux-only but not gated, and `desktop-windows.yml` runs `cargo test --workspace` (from reading the sources, not run on Windows). mio on Windows sets the error flag only for `POLL_CONNECT_FAIL`, so `ready(Interest::ERROR)` times out with "no reset arrived"; a Winsock reset maps to `ConnectionReset`, not `BrokenPipe`. `abortable_source.rs:54` also uses a fixed 200 ms sleep, forbidden by CODING_STYLE.md line 194. Fix: detect the reset portably, waiting on an event with a timeout and accepting the error kind of each platform; otherwise put these tests behind `cfg(target_os = "linux")` and say that Windows is unproven.

Non-blocking:

3. `session_reader.rs:79-83` and `:56`: after a writer panic the peer sees an ordinary end, not a reset (probe: `is_reset() == false`). PROTOCOL.md section 5 says a failed session is aborted, and the reader panic does reset. Call `reset_when_closed()` here too and assert it in the writer panic test.
4. `session_reader.rs:261-264`: narrow race, by reading only. If the writer panics while the reader is in `send_reply`, the consumer gets `ClosedLocally` instead of a failure. When `!self.close.is_requested()`, return `Failed(Unexpected)`.
5. `stranger_tests.rs:259`: `alive_tasks() > 0` is always true there, because the trusted sockets are still open. It proves nothing about the outgoing session; assert that one directly.

Judgements: choice (a) matches the specification. Choice (b) is consistent, refused means refused at the responder check. Choice (c) is not acceptable as written, finding 1 is the smallest correct change; do not keep the admission slot until the consumer takes the session, because rule 7 and D-88 need it free from the close request. Both surviving defects: keep the code, no test needed. Place release is correct on every path traced, no deadlock seen.

Checks run by the reviewer: 256 session library tests, clippy and fmt on both crates, style gate, all clean. Not rerun: full workspace tests, cargo deny, fuzz build, 200 session runs, planted defects.

## Engineer round 3 summary (fixes of code review round 1, wdt-rust-engineer, 2026-12-28)

- Finding 1: the pending-handshake place is held until `send(...).await` completes. Tests `sessions_behind_a_full_listener_queue_wait_for_the_consumer_as_pending_handshakes` and `a_successor_that_finds_the_listener_queue_full_still_reaches_the_consumer`; both fail on the old `try_send`.
- Finding 2: both TCP reset tests are Linux-only by `cfg(target_os = "linux")`, the fixed sleep is gone. Windows reset behaviour is unproven, no Windows test observes it.
- Finding 3: `session_reader.rs` resets on any `Failed` end, and when the writer is gone without reporting its end (wider than asked: also a panic while closing). Asserted in the writer panic test and the "writerPanic" place test.
- Finding 4: closed writer with no close requested gives `Failed(Unexpected)`; test `a_reply_to_a_writer_that_goes_down_unasked_fails_the_session_and_resets_the_connection`.
- Finding 5: the test now asserts the outgoing socket is held at 5 s less 1 ms and dropped after.
- Planted 5, caught 5. The first `ClosedLocally` run hung, because the new test had no time limit; limit added, all 5 run again.
- 200 of 200 session runs, 258 tests each, 1 to 64 threads. 720 workspace tests pass; clippy, fmt, fuzz build and style gate clean. Size 389 added, 139 deleted in 15 tracked files, 892 lines in 6 new files.
- `cargo deny --locked check` fails on advisories only: RUSTSEC-2026-0724, zbus 5.19.0 through tauri-plugin-single-instance 2.5.5, fixed in zbus 6.9.0. Confirmed by the orchestrator. Not caused by this WP, which changes no dependency; tracked as FU-116.
- Open: PROTOCOL.md 4.6 says a pending handshake ends with the peer's `deviceHello`; with fix 1 it stays counted until the hand-over (FU-117).

## Code review round 2, narrow confirmation (wdt-code-reviewer, 2026-12-28): APPROVE

- All five findings fixed, each with a test that proves it, except that reset behaviour on Windows stays unproven.
- The wider reset (finding 3) is safe: no path that must end gracefully is a `Failed` end, and a writer gone without reporting means only a panic. One theoretical race: the peer violates the protocol in the same reader poll in which the owner's close is already fully written; section 5 demands an abort for a violation, so acceptable.
- The held permit neither leaks nor deadlocks. By reading only, except the dropped receiver, which is tested. A session that ends while waiting keeps its permit until the consumer takes it, bounded at 16; no test, optional.
- Windows: no dead code or unused import found by reading; a cross-target clippy run was not possible (`ml64.exe` missing). The first proof is the Windows CI run.
- Checks run: 258 session library tests, clippy on Linux, fmt, style gate, all clean. The 200 runs, planted defects and full workspace tests rest on the engineer's report.

## Security review round 1 (wdt-security-reviewer, 2026-12-28): APPROVE

No blocking finding. Non-blocking, tracked in STATUS.md:

- N1 (FU-118), older than this WP and conforming to section 5 rule 3: kernel memory escapes every limit. `graceful_close.rs:31`, `session_reader.rs:57-60`: a stranger floods Pings, never reads, and stops just before our send buffer is full; the writer reports `DirectionEnded`, after 5 s we close without a reset, the place is freed and the kernel keeps the unsent data. Measured with plain Python sockets on loopback, not through WDT: 3 of 3 sockets stayed in FIN-WAIT-1 with 1.8 MB each for 339 s. Computed, not measured: one address could reach about 600 MB. Fix: `reset_when_closed()` when a stranger's 5 s wait for the peer's end runs out, the same in `incoming_connection.rs:63`; trusted sessions unchanged. Changes rule 3 and an assertion at `stranger_tests.rs:167`, so the architect decides first; code before WP-1.6.
- N2 (FU-119), by reading: ended sessions keep their inbound queue while they wait for the consumer (`incoming_connection.rs:46`, `session_listener.rs:20`), up to 32 sessions and about 128 MiB behind a stalled consumer, above the 64 MiB of D-88. Fix: a duty in ARCHITECTURE.md section 4 that the listener's consumer takes each session at once and never awaits a peer, a user or storage between two; into the WP-1.6 brief.
- N3 (with FU-118): `incoming_connection.rs:21`, `permit` is an `Option` only for tests, so production code that omits it is unlimited. Make it required, tests take a real permit.

Answers: application sockets of strangers are bounded at about 29 with one pairing token (16 pending, 4 open, 1 per token, 8 closing). Lockout of new incoming connections behind a slow consumer, or by four addresses with 4 silent handshakes each, is possible, acceptable, and not worse than before. Eviction reaches only connections that are already closing; a just removed device never counts. A peer cannot influence its classification. Panics release everything; no profile may set `panic = "abort"`. Disclosure: only that another stranger connected, acceptable.

FU-117: holding the place until the hand-over is the right rule, Kotlin must do the same. Proposed for 4.6: a pending handshake counts from accept until its session is in the bounded hand-over queue (16), also when the session has already ended, or until the socket of a failed or refused connection is closed; the 10 s handshake timer still ends with `deviceHello`; a session registered under 4.7 is never dropped because the queue is full. Section 10 should list as an accepted risk that four local addresses can fill the 16 pending places, and name N1 or the reset that removes it.

Checks run: 258 session library tests. Clippy, cargo deny, fuzz build and the 200 runs not rerun.
