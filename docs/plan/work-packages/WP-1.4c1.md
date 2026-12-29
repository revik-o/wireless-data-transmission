# WP-1.4c1: Kotlin session layer part 1: connection, frames and the handshake in both roles

- Owner agent: wdt-android-engineer
- Lane: A
- Path scope: `android/core/session/`, `android/core/protocol/` (only the range overload of `RecordCodec.decode` and what S7 below needs), `android/core/conformance/` (suites for the handshake and limit cases), `android/detekt.yml` only if a named caller of a test hook moves
- Tags: `security`, `protocol`
- Depends on: WP-1.4a4, WP-1.4b2, WP-1.4b3, WP-1.4d
- Size: at most 1,500 changed lines, tests included. Estimate before you write; if it does not fit, stop with a report and propose the cut

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. The engineer does not commit.

## The five parts of WP-1.4c

1. **1.4c1 (this one)**: one connection as an abstraction, frames, the handshake in both roles with its deadlines, the first record, the trust decision, the established result.
2. 1.4c2: the open session: reader and writer coroutines, the two queues, binding and purposes, message families and directions, keepalive, blocked delivery, trust before each record.
3. 1.4c3: every end: graceful, revocation, abort, registry, simultaneous connections, the places of strangers; `trust.json`.
4. 1.4c4: the listener, connection limits and real sockets (`java.net`), buffers, zero linger; tests over TCP on the JVM and on the API 19 emulator.
5. 1.4c5: the code exchange, `pairingRequest` checks, rates, `PairingAdmission`; the pairing scenarios that the session decides (the counterpart of WP-1.3p).

Do not build ahead for parts 2 to 5, but shape the types so that they fit: the Rust crate `desktop/crates/wdt-session/src/` shows the roles (`handshake_channel.rs`, `handshake_deadlines.rs`, `initiator_handshake.rs`, `responder_handshake.rs`, `responder_trust_check.rs`, `connection_intent.rs`, `local_trust_view.rs`, `session_error.rs`). Same behaviour on the wire, idiomatic Kotlin inside. The style of `core/crypto` is the model for the rest.

## Goal

Two Kotlin peers, or a Kotlin peer and a scripted one, run the whole start of a connection over an abstract blocking byte connection: preamble, Noise XX, first record, trust checks. The result is either an established handshake that owns its ciphers, or one typed failure, with exactly the bytes on the wire that PROTOCOL.md asks for.

## Read first

`docs/style/CODING_STYLE.md`; PROTOCOL.md 4.1, 4.2, 4.3 (without "Trust changes"), 4.5 (the token at the responder), 5 (frames only), 6.2, 8 (rows of the handshake), 9, 11 (items about the handshake); ARCHITECTURE.md section 4 "Trust store, sessions and record consumers" duty 5; CROSS_LANGUAGE_NETWORKING.md section 4 and "Failure names"; `docs/protocol/vectors/README.md` (handshake and limit cases); D-06, D-81 to D-83, D-89 points 1 and 4.

## Scope

1. A small connection abstraction with blocking reads and writes, an end of the own direction, and a close that may run at any moment from another coroutine and unblocks a read or write. An in-memory implementation for the tests. No `java.net` here.
2. Preamble in both directions, with the version refusal in cleartext.
3. Frames: the 2-byte length and the body; the length is checked before anything is allocated or decrypted. The first encrypted record may have at most 4,096 bytes plus record type and tag, checked on the frame length (R5 of `reviews/WP-1.3i.md`), so that 17 to 4,113 bytes are the only first frames read. `RecordCodec.decode` gets an overload with a range, so that no further full copy arises (D-89).
4. The handshake of the initiator and of the responder on top of `InitiatorHandshake` and `ResponderHandshake` of `core/crypto`, with the frame and phase deadlines of 4.2. A deadline counts complete frames, never bytes: a peer that drips single bytes gets no extension. The time comes from an injected clock, tests use virtual time.
5. `connectionIntent` and `hello`: a payload of message 3 that does not parse is `handshakePayloadInvalid`; the first `error` of any kind ends the handshake; `protocolVersion` is compared with the preamble. The decoder returns "hello or refused" as one result type (S7 of `reviews/WP-1.4a2.md`).
6. The trust decision of 4.3 for each connection purpose over `LocalTrustView` (all questions answered from memory without waiting): visibility, unknown and trusted devices, a valid pairing token, the expected fingerprint of the initiator, identity reset during the handshake. The own key first, before every other check: as the responder `untrustedPeer` as the only record, then the close, for each purpose, also with a valid token and with visibility `everyone`; as the initiator an abort after message 2 with `remoteKeyMismatch`, also when the own fingerprint is the expected one. Compare `PairingToken` values only through their constant-time comparison (S8).
7. The established result owns the ciphers, the remote fingerprint, the role, the purpose, the token that admitted it and the seed of the code exchange. Whoever takes the ciphers closes them.

## Rules from earlier reviews (each needs a test)

- `takeCiphers()` only after the trust check. `TransportCiphers` and the handshake are closed in a `finally` on every path, Errors included. Any Throwable of the crypto module ends the connection, no second try.
- The reader alone owns a frame array until `decryptInPlace` returns, uses only the returned length, and reads nothing from it after an exception.
- `close()` from another coroutine at any moment, also between two steps of the handshake: no state is used after that, no secret stays, and the caller gets the reason of the close and not an exception of a primitive.
- `CancellationException` is never swallowed and never turned into a protocol failure.
- No key, token, nonce, hash or code in a `toString()`, exception text or log.
- Do not run Noise or a blocking read on the caller's dispatcher: the dispatcher is injected.

## Tests

- The handshake and limit vectors that the Kotlin suites do not play yet, among them the 45 session-layer limit cases and `own-key.json` (6). Say for each file how many cases are decided here and how many wait for which part, and assert both numbers.
- Both roles against a scripted hostile peer: wrong version, wrong length, a first frame of 4,114 bytes, a payload that does not parse, an early end after each message, silence after each message, one byte at a time, an expired and a foreign token.
- Every deadline exactly at its limit and just before it, on virtual time. No sleeps.
- Planted defects in a scratch copy, one at a time, at least: own key checked after the token; phase deadline restarted by a partial frame; first frame checked after decryption; ciphers not closed when the trust check refuses; first `error` ignored; `protocolVersion` not compared; expected fingerprint not compared; identity reset not noticed. Report caught of planted.

## Acceptance

- `cd android && ./gradlew test`, `./gradlew lint detektMain detektTest ktlintCheck animalsnifferMain`, `./gradlew assembleLegacyDebug assembleModernDebug`, style gate for `android/`: all without a failure, with numbers. Suites that go to the emulators run there in CI after the push.
- Java 7 level APIs only in `core/*` (API 19, `animalsnifferMain`).
- No git writes except intent-to-add, no planted defect left in the checkout. `/tmp` is almost full: scratch copies and Gradle folders go to `~/.cache/wdt-wp14c1`.
- Report under 35 lines: what was built, the shape for part 2, case numbers, planted defects, what a peer can still do, NEW DEPENDENCIES, SHARED FILE CHANGES PROPOSED, CHANGED PATHS.

## Split (orchestrator, 2026-12-29, after the engineer's estimate of about 2,100 lines)

- **WP-1.4c1a, "the wire up to message 3"**, about 1,250 lines, cap 1,500: scope points 1, 2, 3 (without the 4,113-byte cap), 4, and `connectionIntent` of point 5 with `handshakePayloadInvalid`; failure types; close from another coroutine; cancellation; injected dispatcher. Result: a completed exchange that owns `HandshakeResult`, with the remote fingerprint and the intent. The two trust points (initiator after message 2, responder after message 3) are required builder parameters without a default. Vectors: of the 74 limit cases 36 here, 16 tampered already in `core/crypto`, 22 wait for 1.4c1b, all asserted.
- **WP-1.4c1b, "first record and trust"**, about 1,000 lines: the first record as "hello or refused" with the 4,113-byte cap, `protocolVersion`, `LocalTrustView`, points 6 and 7, `takeCiphers()` only after the check. Seven of the eight planted defects listed above belong here; "phase deadline restarted by a partial frame" belongs to 1.4c1a.
- Corrections: `own-key.json` counts 5 decided and 1 waiting for WP-1.4c5 (case 4 also needs `pairingRequest`), with a dedicated test of its own-key half in 1.4c1b. The detekt file is `android/config/detekt/detekt.yml`.

## Demands for 1.4c1b (from `reviews/WP-1.4c1a.md`, each needs a test)

Cap 1,500 changed lines.

1. `takeCiphers()` moves the keys out of `HandshakeResult`: register `TransportCiphers` with `owning` in the same step.
2. The first record is exchanged inside `attempt.run` under the same phase deadline; at the handover the watchdog ends.
3. No result crosses a cancellation point unowned. `withContext { exchange() }` cancelled at the finish left connection and keys open in some rounds: hand over through a callback inside `run`, or close in a `finally` when nobody took it. Test it over many rounds.
4. Trust points answer from memory. The identity generation and the trust subscription are taken before the TCP connect (initiator) or before the preamble (responder) and read again after the check.
5. An identity reset does not close the `StaticKeyPair` under a running responder; the peer gets `untrustedPeer` and not a reset.
6. The payload arrays that carry the token are wiped.
7. One established result owns the connection and the ciphers; closing it closes both (SN4).
8. The phase starts at `minOf(connectionEstablishedAtMilliseconds, clock.milliseconds())` (SN5).
9. A refusal of the responder's trust point sends its `error` record first (4.3), then closes as 4.3 says; `RefusedLocally` and `RefusedByPeer` get their producers.
10. `SessionException` and the mapping functions leave SessionFailure.kt (one public top-level type per file). When `HandshakeAttempt` passes about 200 lines, ownership and end move to a class of their own.
11. One test runs the watchdog on a thread of its own instead of `Dispatchers.Unconfined`.
12. The refusal in the preamble follows PROTOCOL.md 4.1 rule 4 (text of 2026-12-29): the responder sends the 8 bytes and does not end its own direction; it discards until the peer's end, the 513th byte, 5 s after the 8 bytes were handed over, or the end of the 10 s phase; then it always closes with a reset, and the outcome stays the refusal. `HandshakeWire.closeRefused` loses its `endOutput()` on the responder side and ends with an abort. Section 11 item 32 lists the cases; real sockets are 1.4c4.

## Second split (orchestrator, 2026-12-29, after an estimate of about 1,900 lines)

- **WP-1.4c1b1, "trust decision"**, about 1,200 lines, cap 1,500: `LocalTrustView`, revocations, identity generation, the initiator's check, the responder's table, scopes, the admitted token, own key first (scope point 6); demands 1, 4, 5, 6, 8, 10, 11, and 9 for `RefusedLocally`; `own-key.json` 5 decided, 1 waiting for 1.4c5, with the test of its own-key half. The result is still the completed exchange, plus scope, admitted token and trust observation. A refused connection closes as section 5 says, as far as one connection can: the `error` record, the end of the own direction, discarding until the peer's end or 5 s with the receiving cipher already dropped, then a reset when the device was unknown and a plain close when it was trusted. The limit of 8 closing connections and the eviction stay in 1.4c3.
- **WP-1.4c1b2, "first record and established result"**, about 1,000 lines, cap 1,500: the `RecordCodec` range overload, "hello or refused", the 4,113-byte cap, `protocolVersion`, `RefusedByPeer`; the established result that owns connection and ciphers, the handover under cancellation (scope point 7, demands 2, 3, 7); demand 12; the 22 waiting limit cases.

## Demands for 1.4c1b2 (besides its line in "Second split", each needs a test)

1. Demands 2, 3, 7 and 12 of "Demands for 1.4c1b".
2. Trust is compared again right before the first `deviceHello` is sent and before the established result is returned.
3. The established result carries the role, the own fingerprint of the key pair of this handshake (4.7 needs both, and the key pair of the store can have changed), the scope and "unverified, pairing only".
4. `AttemptOwnership.end()` calls `connection.close()` when the reset is withheld, so that an `Error` between `withholdReset()` and `use` leaves no open socket (SN4).
5. The key pair of an attempt is its own copy (ARCHITECTURE.md section 4, duty 3 of the trust store, 2026-12-29). `core/crypto` gets `StaticKeyPair.copy()` with its own private bytes; a closed one fails with `KEY_PAIR_CLOSED`. `LocalTrustView.copyStaticKeyPair()` replaces `staticKeyPair`; both roles call it at the start of Noise, no longer before the preamble, and close the copy in every outcome; after the Noise messages only the fingerprint is kept. The identity generation is still read before any byte. Tests: a reset during a handshake still gives `untrustedPeer`; every copy is closed after success, failure and cancel. The path scope of 1.4c1b2 therefore includes `android/core/crypto/` for this copy function and its tests.
6. The initiator reads the responder's `error` as the first record: `RefusedByPeer`.
