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
