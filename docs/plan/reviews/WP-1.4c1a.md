# WP-1.4c1a reviews

## Engineer report summary (wdt-android-engineer, 2026-12-29): complete

- 1,486 changed lines, 21 files, all in `android/core/session/`. Built: `ByteConnection`, `FrameReader`, preamble both ways, frame and phase deadlines on an injected `MonotonicClock`, `ConnectionInitiator` and `ConnectionResponder`, failure types, injected blocking dispatcher. The two trust points are required builder parameters.
- For 1.4c1b: `HandshakeAttempt` runs once, `exchange()` returns `CompletedExchange(handshakeResult, connectionIntent)`. After the handover `attempt.close()` does nothing and the caller owns the connection; a first record under the same phase deadline goes inside `attempt.run`. A refusal of the responder's trust point aborts without an `error` record, 1.4c1b adds it. The real socket (1.4c4) must keep: `abort()` unblocks a read or write from another thread; `abort()` after `close()` does nothing and does not throw.
- Vectors: 74 limit cases = 36 played here, 16 tampered in `core/crypto`, 22 wait for 1.4c1b; asserted.
- Planted defects 20 of 20 at the end; the first pass showed one real gap in a test (Noise handshake of the responder not closed), fixed, also for the initiator.
- Failure on record: `HandshakeDeadlineTest`, "a write that the peer never takes ends at the phase deadline", `TimeoutCancellationException` at load 4.14: a race in the test, fixed there and in one more test.
- `./gradlew test` 392 tests, 0 failed, 0 skipped; lint, detekt, ktlint, animalsniffer, four assembles, `checkLicenses` successful; legacy release has one dex (8,078 method references), no conformance package in a release APK (first point of FU-134's dex check). One test assertion was added after that run; `core:session` 29 of 29, detektTest, ktlintCheck and style gate again.
- A peer can still: hold a connection for up to 10 s (5 s for each frame, no limit on parallel handshakes here, 1.4c4); cause X25519 work before it authenticates; after a version refusal send bytes that are discarded for up to 5 s. A trust point that blocks is not interrupted.

## Code review round 1 (wdt-code-reviewer, opus, 2026-12-29): REQUEST_CHANGES

Bytes, message order, limits and failure names match PROTOCOL.md 4.1, 4.2, 8 and the Rust crate. M = `src/main/kotlin/com/revik/wdt/session`, T = `src/test/kotlin/com/revik/wdt/session/handshake`.

Blocking:

- B1 M/handshake/HandshakeAttempt.kt:129-130: `abandon` calls `connection.abort()` before it closes the resources, without a `finally`. When `abort()` throws, `HandshakeResult` stays open, `takeCiphers()` succeeds, and the throw replaces the real failure. Close in a `finally`, keep the original failure, test with a throwing `abort()`.
- B2 T/HandshakeFixtures.kt:155, used by HandshakeCloseTest.kt:13: `remoteStaticPublicKey()` is null at all five waits anyway, so the assertion cannot fail; two planted defects survive. Assert that the next step gives `HANDSHAKE_OUT_OF_ORDER` (`readFirstMessage(ByteArray(32))`, `readThirdMessage(ByteArray(65))` on the responder, `readSecondMessage(ByteArray(96))` on the initiator), and the number of owned resources at each wait.
- B3 M/handshake/HandshakeAttempt.kt:100-101, 114: no test reaches `ConnectionFailed` or `Cryptography`. One test for an `IOException` without a local close, one for a crypto failure without a wire name (a closed `StaticKeyPair`).

Non-blocking:

- N1 ConnectionInitiator.kt:30, ConnectionResponder.kt:31: no test for `ensureOpen()` before the trust point.
- N2 HandshakeDeadlines.kt:24: no test; without it a write that blocks after a complete frame ends at the old frame deadline and not at the phase deadline.
- N3 HandshakeWire.kt:25: header and body in one write (CROSS_LANGUAGE_NETWORKING.md section 3), not tested.
- N4 HandshakeAttempt.kt:81: the watchdog runs on the caller's dispatcher and also waits there for the Noise lock; on the same single thread as the blocking dispatcher the 5 s deadline never fires. Use a dispatcher that never blocks.
- N5 HandshakeAttempt.kt:117-120: `entries.first` throws for `PROTOCOL_VIOLATION` and `MALFORMED_MESSAGE`; unreachable today, 1.4c1b reaches it. Map every `ProtocolFailure` exhaustively.
- N6 M/SessionFailure.kt:16: one `Refused` for both sides; 1.4c1b needs refused by the peer and refused locally.
- N7 HandshakeAttempt.kt:62: deadlines are made outside the `try`; lines 53-54: two lock sections, one is enough; line 33: `ownedResources` exists only for tests.
- N8 HandshakeWire.kt:42: after 5 s without the peer's end the responder resets, Rust closes without a reset. One sentence for the architect: 4.2 rule 5 does not name the refusals of 4.1 that both sides close gracefully.
- N9 T/HandshakeLimitVectorTest.kt:70-72: valid lengths pass on any failure other than `MESSAGE_LENGTH`; assert that the body was read and the expected kind.

A trust point that blocks holding `exchange()` is acceptable (duty 5): the connection is aborted at the deadline and nothing stays open. 29 of 29, 10 of 10 forced reruns at load 13 to 24, 1,500 rounds of cancel or close at the finish: none left open or with a wrong reason. Planted 18, caught 10, the 8 survivors are the findings above. One run in the checkout ended at the reviewer's own limit of 580 s before any test started (load 68).

## Security review round 1 (wdt-security-reviewer, opus, 2026-12-29): REQUEST_CHANGES, N4 raised to blocking

- SB1 HandshakeAttempt.kt:81-82: the watchdog inherits the caller's dispatcher. When that is the blocking pool, silent strangers hold every thread and no deadline of anyone fires again (shown: pool of 4, 4 silent connections, 1 honest one, nothing aborted at 600 s; cancelling the callers did nothing). ARCHITECTURE.md section 5 puts all IO on `Dispatchers.IO`, shared with sessions and disk workers. Required: (a) the watchdog on its own dispatcher, never the inherited one, where nothing that blocks may run; (b) a second line without the watchdog: the deadline is checked after every `read` in `FrameReader.readExactly` and in `discardUntilPeerEnd`, the phase deadline before every write (today message 3 can still leave after 10 s); (c) test: caller and blocking work on the same single thread, a silent peer ends at 5 s, a flooding one too.
- On B1: the throw of `abort()` must not leave `abandon` on any of its three paths (watchdog, `close()`, `finally` of `run`), attach it as suppressed; try `connection.close()` too; the contract says that `abort()` never throws and always unblocks.
- SN1 HandshakeWire.kt:47-51: the discard after a version refusal has no byte limit (512 proposed) and never looks at the clock. Rust drains without a byte limit too (`graceful_close.rs:16`).
- SN2 HandshakeDeadlines.kt:14, HandshakeAttempt.kt:62: the 10 s start in `run`, 4.2 rule 2 counts from the accept. Pass the instant of accept or connect to the builder. Rust also starts in `run`.
- SN3 SessionFailure.kt:24-36: `SessionException.message` contains the text of the platform's `IOException`, which can name address and port. Only the class name in the text, the exception as `cause`.
- SN4 CompletedExchange.kt:14: `close()` closes the keys, not the connection. One result that owns both, at the latest in 1.4c1b.
- Held: the trust point (no completed exchange without it, same key as `HandshakeResult`), one run for each attempt, at most 330 bytes read before authentication, hostile keys fail before message 2, 6,000 fuzzed handshakes gave only `SessionException` without a secret and with everything closed, a failure is a reset without a record. Not tested: real sockets, Android 4.4.

Demands:

- 1.4c1b: (1) `takeCiphers()` moves the keys out of `HandshakeResult`, so register `TransportCiphers` with `owning` in the same step. (2) The first record inside `attempt.run` under the same phase deadline; at the handover the watchdog ends. (3) No result crosses a cancellation point unowned: `withContext { exchange() }` cancelled at the finish left connection and keys open in 3 and 10 of 300 rounds; hand over through a callback inside `run`, or close in a `finally` when nobody took it; test it. (4) Trust points answer from memory; the identity generation and the trust subscription are taken before the TCP connect (initiator) or before the preamble (responder) and read again after the check. (5) An identity reset must not close the `StaticKeyPair` under a running responder, or the peer gets a reset in place of `untrustedPeer`. (6) Wipe the payload arrays that carry the token. (7) SN4.
- 1.4c2: read loops check the clock themselves too; the silence and stall watchdogs run on the dispatcher of SB1.
- 1.4c3: revocation, reset and replacement call `attempt.close()` or the connection's abort directly, never only `job.cancel()`.
- 1.4c4: (1) the limits (10 for each 10 s, 4 for each address, 16 in total) are checked before an attempt or a coroutine exists; the place is held until the worker thread has returned. (2) The blocking pool has room for all pending handshakes plus sessions and disk workers; test 16 silent peers and one trusted session that keeps working. (3) `abort()` is idempotent, never throws, sets zero linger and unblocks read and write, shown on the API 19 emulator in a loop with a thread count. (4) `soTimeout` as a backstop. (5) Unexpected runtime exceptions and `AssertionError` of old Android sockets become `IOException`; the accept loop survives any Throwable of one connection. (6) `read` never returns 0.
- 1.4c5: a token's rate and single use count only after message 3; a wrong, expired or missing token gives the same answer on the wire.

For wdt-architect: 4.1 or 4.2 rule 5 says how status `01` and `02` close, with a byte limit for the discard (SN1, N8); the 10 s include the time before the handshake code runs (SN2); ARCHITECTURE.md section 5: deadlines never share threads with blocking IO.

## Directions for the fix pass (orchestrator)

B1 to B3, N1 to N7, N9, SB1, SN2, SN3 now. SN1: only the clock check now; the byte limit waits for the architect and then goes to both languages. SN4 in 1.4c1b. Rust gets SN2 and the byte limit in a later lane B package (FU-138). Cap 1,850 lines.

## Engineer, fix pass (2026-12-29)

- 1,847 changed lines, 24 files in `android/core/session/`. All directed findings handled. B1 `abortAndUnblockWithoutThrowing()`, resources closed on all three paths, `connection.close()` tried, the throw suppressed on the failure; `close()` also runs after a successful abort. B2 and B3 as asked. N1 needed a phase check before the trust point. N5 new `SessionFailure.Protocol`; N6 `RefusedLocally` and `RefusedByPeer`. N7 `ownedResources` stays, `abandon` reads it.
- SB1: required `watchdogDispatcher(NeverBlockedDispatcher)`; `build()` refuses the same instance for both, it cannot see two views that share threads. Cancellation closes from the watchdog side. Clock checked after every read and in the discard loop, the phase before every write. Single-thread tests with a silent and a flooding peer.
- SN2 required `connectionEstablishedAtMilliseconds`; SN3 class name only. Not done as directed: N8, SN4, byte limit of SN1.
- Planted 27 of 27, the eight survivors included. `./gradlew test` 402 tests, 0 failed, 0 skipped; static checks, four assembles, `checkLicenses`, dex report (one dex, 8,078) and style gate clean.
- On record: `CoreSuppressionTest` failed once because its text search for "Suppress" also matches `addSuppressed`; the engineer changed the code (`use {}`), not the check.

## Security review, confirmation (wdt-security-reviewer, opus, 2026-12-29): APPROVE

- SB1, B1, SN1 (clock), SN2, SN3 confirmed. The pool probe again: all four silent strangers aborted at 5 s, also on `job.cancel()`, and the honest peer completed. 6,000 rounds of cancel, close or deadline at the finish: delivered or aborted with closed keys and the right reason, nothing left open.
- Real gap for 1.4c4: `build()` accepts `shared.limitedParallelism(1)` as the watchdog, and the attack works again.
- SN5 HandshakeDeadlines.kt:15 (goes to 1.4c1b): start with `minOf(connectionEstablishedAtMilliseconds, clock.milliseconds())`, with one test; an instant ahead of the clock extends the phase today. No peer can influence it.
- Added demands for 1.4c4: one watchdog dispatcher for the app that shares no thread with blocking work (`Dispatchers.Default` or its own thread, never a view of the blocking pool, `Unconfined` or `Main`), tested with the real composition and a full blocking pool; `close()` of the real connection is idempotent, never blocks (no drain, no linger wait) and keeps the reset after an abort; the instant of accept or connect comes from the same `MonotonicClock`.

## Code review, confirmation (wdt-code-reviewer, opus, 2026-12-29): APPROVE

- B1 to B3, N1 to N7, N9 fixed, no assertion weaker, all eight survivors caught by the assertion written for them, 8 more planted defects in the new code caught (16 of 16). 39 tests, 0 failed. `ownedResources` acceptable; `HandshakeAttempt` has one responsibility (177 lines; past about 200, ownership and end move to a class of their own).
- For 1.4c1b: SessionFailure.kt:44-60 holds the failure type, `SessionException` and two mapping functions, one public top-level type per file (CODING_STYLE.md section 6). HandshakeFixtures.kt:149: every test runs the watchdog on `Dispatchers.Unconfined`; add one with a watchdog thread of its own, at the latest in 1.4c4.
