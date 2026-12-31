# WP-1.4c2: Kotlin session layer part 2: the open session

- Owner agent: wdt-android-engineer
- Lane: A
- Path scope: `android/core/session/`, `android/core/protocol/` (`ProtocolTimeouts`, `RecordCodec` and `Record` for point 3, and what a missing encoder or decoder entry needs), `android/core/conformance/` (only when a suite must play new cases)
- Tags: `security`, `protocol`
- Depends on: WP-1.4c1b2
- Size: at most 1,500 changed lines, tests included, deletions counted. Estimate first; when it does not fit, stop with a proposed cut. A natural cut: 1.4c2a the reader, the writer, queues, keepalive and deadlines; 1.4c2b binding, families, directions and trust before each record

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. The engineer does not commit.

## Goal

An established result of WP-1.4c1b2 becomes an open session: a consumer sends records and messages and collects what the peer sends, in order, with bounded memory. Every record is checked against its place, its direction and the current trust before the consumer gets it. The session notices a silent peer, a stalled write and a consumer that does not take its records.

Every kind of end other than "the session is over with this reason" belongs to 1.4c3: graceful close with queued records, revocation close with closing records, replacement, registry, eviction, places of strangers. Here an end is an abort with a typed reason; leave one clear seam for the rest.

## Read first

`docs/style/CODING_STYLE.md`; PROTOCOL.md 4.3 "Trust changes", 4.9, 5 (records, keepalive, blocked delivery, message handling), 6.2, 8; section 11 items 31 to 34; ARCHITECTURE.md section 4 "Duties of a record consumer" and section 5; CROSS_LANGUAGE_NETWORKING.md section 4 (rows: threading, queues, frame buffers, full inbound queue, queue after the end, silence timeout, write stall); D-82, D-83 points on trust, D-89 points 1 and 4, D-93 point 5; reviews: the demands for 1.4c2 in `reviews/WP-1.4b2.md` (a, c), `WP-1.4b3.md` (f, g), `WP-1.4c1a.md`, `WP-1.4c1b1.md`, `WP-1.4c1b2.md`; `reviews/WP-1.3i.md` (B1, R2).
Rust with the same behaviour: `session_reader.rs`, `session_writer.rs`, `session_guard.rs`, `session_binding.rs`, `message_family.rs`, `message_direction.rs`, `session_inbound_stream.rs`, `record_withdrawal.rs`, `sending_tests.rs`, `blocked_delivery_tests.rs`.

## Scope

1. Reader and writer coroutines on the injected blocking dispatcher, one of each for a connection. All watchdogs (silence, write stall, binding deadline) on the `NeverBlockedDispatcher`. Read loops also check the clock themselves after every read.
2. Queues: outbound 16, inbound 16, inbound 1 for a device that was unknown at the responder's check. `send` suspends, never `trySend`, and never throws a `CancellationException` that belongs to the session: a closed session is a typed result.
3. Frame buffers as in D-89: the array of a written frame has the size of its record; the reader decrypts in place, hands that array on, and never holds a second 64 KiB for one record. Today `RecordCodec.decode` copies the payload of a `DataSegment`: a decoded segment refers to its range in the frame array instead, which the session never touches again after the hand-over.
4. Binding: the first message binds a `control` session to a purpose, with the 10-second binding deadline; what may come before it and after it; families and directions of 4.9 for each purpose; `transferNotFound`, `unexpectedMessage`, `protocolViolation` with what each costs. An admitted token means "pairing only" whatever the scope says, also with visibility `everyone`; "for that transfer only" is asked again at the first message. `ClipboardFilesRequest` has a `transferIdentifier` but is not a `TransferMessage` (FU-104).
5. Trust: the session subscribes to the revocations first and compares the values of the admission second, then compares before each record and again right before it hands a record over. `LocalTrustView` gets the stream for this. The stream may lose events; the comparison is what counts. The session answers the question "was trust removed" for its consumer.
6. Keepalive: Ping and Pong; a Ping costs no log line, trace event, queue place or new coroutine; its Pong is left out when the outbound queue is full. Pings never extend the binding deadline.
7. Silence and stall: the silence timeout counts complete frames, never while the reader waits for room in its own queue; the write stall; blocked delivery as section 5 says, without a timeout for a slow consumer.
8. The exchange of codes and `pairingRequest` rates are 1.4c5: until then the three code messages and a `pairingRequest` are `unexpectedMessage` on every session, with one test that names this, so that nothing half-built is reachable.

## Rules from earlier reviews (each needs a test)

- The reader alone owns a frame array until `decryptInPlace` returns; nothing is read from it after an exception. Any Throwable of a cipher ends the session, no second try.
- A flood of ready records never keeps the reader from noticing the end: a stranger sends 1-byte Pings without pause, and the binding deadline, a removal of trust and a close by the user each still end the session on time.
- A writer failure does not lose readable last records: reading goes on for at most 5 s after it, then the end.
- A consumer that stops collecting, is cancelled or never collects leaves no coroutine, thread, cipher or socket open.
- `CancellationException` is never swallowed. No secret in a `toString()`, log or exception.

- The owner of an established handshake chooses the end (ARCHITECTURE.md section 4, "Who owns an established handshake"; PROTOCOL.md section 5 rules 8 and 9): a stranger always gets a reset, also when the peer ended first. When the callback cannot take the handshake, it throws without calling `close()` on it.
- From the review of WP-1.4c1b2: the handover callback starts the session so that it always runs or closes everything (`scope.launch` on a cancelled scope never runs); `NonceExhausted` and `TransportCipherDisabled` are a protocol violation, as section 5 says for the nonce.

## Tests

- Virtual time and the in-memory connection; no sleeps. Each deadline just before, at and after its instant, with the reason of the end asserted.
- One test with a watchdog thread of its own and a blocking pool that is full.
- Many rounds of send, receive, close and cancel at the same moment with real threads: nothing left open, no record out of order or twice.
- The vectors that the open session decides: name the files and numbers, assert decided and waiting for each.
- Planted defects in `~/.cache/wdt-wp14c2`, one at a time, at least one for each scope point and each rule above. Report caught of planted.

## Acceptance

- `cd android && ./gradlew test`, `./gradlew lint detektMain detektTest ktlintCheck animalsnifferMain`, `./gradlew assembleLegacyDebug assembleModernDebug`, style gate: no failure, with numbers.
- No git writes except intent-to-add; nothing large in `/tmp`; no planted defect in the checkout.
- Report under 35 lines: what was built, memory of a session at its worst (computed), case numbers, planted defects, what 1.4c3 needs, what a peer can still do, NEW DEPENDENCIES, SHARED FILE CHANGES PROPOSED, CHANGED PATHS.

## Split (2026-12-31)

The natural cut is taken. Each part has its own cap of 1,500 changed lines, its own reviews and its own commit.

- WP-1.4c2a: scope points 1, 2, 3, 6 and 7, and from point 4 only the 10-second binding deadline if the uncommitted work already has it. Rules: frame array ownership, flood of Pings against the end and the deadlines of this part, writer failure, consumer that stops, `CancellationException`, no secrets, the handover callback, `NonceExhausted`. An end is an abort with a typed reason.
- WP-1.4c2b: scope points 4, 5 and 8, with their rules and tests, and the vectors that depend on them. No part of 2a may make a session reachable for a consumer without the checks of 2b: `OpenSession` stays unused by production callers until 2b is in, and the report names how that is ensured.

The point "a removal of trust ends the session on time" belongs to 2b.

From the review of 2a (`reviews/WP-1.4c2a.md`), 2b also takes: the binding deadline in `SessionWatch.overdue`; the decode of a control message from its range in the frame, so that no second array of 64 KiB exists for one record (D-89 point 4); the other demands listed there. The rule about a consumer that never collects, or is cancelled before its first dispatch, moves to 1.4c3.
