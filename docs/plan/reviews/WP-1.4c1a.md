# WP-1.4c1a reviews

## Engineer report summary (wdt-android-engineer, 2026-12-29): complete

- 1,486 changed lines, 21 files, all in `android/core/session/`. Built: `ByteConnection`, `FrameReader`, preamble both ways, frame and phase deadlines on an injected `MonotonicClock`, `ConnectionInitiator` and `ConnectionResponder`, failure types, injected blocking dispatcher. The two trust points are required builder parameters.
- For 1.4c1b: `HandshakeAttempt` runs once, `exchange()` returns `CompletedExchange(handshakeResult, connectionIntent)`. After the handover `attempt.close()` does nothing and the caller owns the connection; a first record under the same phase deadline goes inside `attempt.run`. A refusal of the responder's trust point aborts without an `error` record, 1.4c1b adds it. The real socket (1.4c4) must keep: `abort()` unblocks a read or write from another thread; `abort()` after `close()` does nothing and does not throw.
- Vectors: 74 limit cases = 36 played here, 16 tampered in `core/crypto`, 22 wait for 1.4c1b; asserted.
- Planted defects 20 of 20 at the end; the first pass showed one real gap in a test (Noise handshake of the responder not closed), fixed, also for the initiator.
- Failure on record: `HandshakeDeadlineTest`, "a write that the peer never takes ends at the phase deadline", `TimeoutCancellationException` at load 4.14: a race in the test, fixed there and in one more test.
- `./gradlew test` 392 tests, 0 failed, 0 skipped; lint, detekt, ktlint, animalsniffer, four assembles, `checkLicenses` successful; legacy release has one dex (8,078 method references), no conformance package in a release APK (first point of FU-134's dex check). One test assertion was added after that run; `core:session` 29 of 29, detektTest, ktlintCheck and style gate again.
- A peer can still: hold a connection for up to 10 s (5 s for each frame, no limit on parallel handshakes here, 1.4c4); cause X25519 work before it authenticates; after a version refusal send bytes that are discarded for up to 5 s. A trust point that blocks is not interrupted.
