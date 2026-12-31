# WP-1.4c3: Kotlin session layer part 3: every end, the limits of a stranger, the registry

- Owner agent: wdt-android-engineer
- Lane: A
- Path scope: `android/core/session/`, `android/core/protocol/` (only what a missing encoder or limit needs), `android/core/conformance/` (only when a suite must play new cases)
- Tags: `security`, `protocol`
- Depends on: WP-1.4c2b (066f5ba), D-97 (aba4b09)
- Size: three parts, each with its own cap of 1,500 changed lines (tests included, deletions counted), its own reviews and its own commit. Estimate first; when a part does not fit, stop with a proposed cut

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. The engineer does not commit.

## Goal

An open session ends the way PROTOCOL.md section 5 says for each reason, so that the last records of an honest peer arrive and a hostile one holds nothing. Then a registry keeps all sessions of this device: one for each purpose, limits for strangers, and an end for every session and attempt of a removed device.

## Read first

`docs/style/CODING_STYLE.md`; PROTOCOL.md 4.3, 4.6, 4.7, 4.9, 5 ("Blocked delivery", "Closing a session" rules 1 to 9), 6.2, 7.3 steps 6 to 8, 8, section 11 items 20, 31 and 32; ARCHITECTURE.md section 4 ("Trust store, sessions and record consumers", "Who owns an established handshake") and section 5; CROSS_LANGUAGE_NETWORKING.md section 4; D-82 point 4, D-83, D-88 points 1 and 2, D-89 points 1, 2 and 4, D-96, D-97; the demands for 1.4c3 in `reviews/WP-1.4c1a.md`, `WP-1.4c1b1.md`, `WP-1.4c1b2.md`, `WP-1.4c2a.md`, `WP-1.4c2b.md`; `reviews/WP-1.3i.md` (B1, R1 to R5); the Kotlin session lines of `docs/knowledge/LESSONS_LEARNED.md`.
Rust with the same behaviour: `close_signal.rs`, `graceful_close.rs`, `closing_stranger.rs`, `session_supervisor.rs`, `session_close_reason.rs`, `session_registry.rs`, `duplicate_key.rs`, `duplicate_session_rule.rs`, `session_displacement.rs`, `connection_limits.rs`; tests `closing_tests.rs`, `revocation_tests.rs`, `session_end_tests.rs`, `stranger_*_tests.rs`. Known differences of Rust: FU-147 in STATUS.md.

## Part 1.4c3a: how one session ends

1. The three closes of section 5 with one place that chooses. Graceful: the own queued records in order, then the `error` that gives the reason, when there is one, then the end of the own direction. Revocation: the queue is dropped, only the closing records go out. Abort as today. Which reason uses which close follows the table of section 5: violations, failures and replacements abort; a missed binding deadline and every `error` other than `untrustedPeer` are graceful; every close with `untrustedPeer` is a revocation close.
2. The closing records: `error` for a refusal of the session layer; on a trust change `transferCancel` before `error untrustedPeer`, on a `control` session bound to a transfer, written by the session layer. They need no room in the queue. An `error` of a consumer stays an ordinary record.
3. Time: 5 s for each record, a write in progress counted from the request, 30 s for all writing, then an abort; at most 5 s for the peer's end. What still arrives is read and discarded without decrypting; the frame array and the `ReceivingCipher` are dropped at the close request.
4. The end of the socket: a stranger always gets a reset, also when the peer ended first or became trusted since; every other connection closes without one. An abort asked for during the wait for the peer's end changes nothing. An eviction is a call of its own that ends the close at once in every phase and that knows whether the connection is a stranger's from the start of the close.
5. A trust change during a graceful close drops the queue and sends `untrustedPeer` alone; the limits run from the first request. A side that has read the peer's end drops its own queue and closes.
6. Received records: D-82 point 4 as built. The consumer gets the end at the close request, not after the drain (R3).
7. A consumer that never collects, is cancelled before its first dispatch, or is cancelled during blocking work leaves nothing open: the session is tied to the completion of its consumer's `Job` (completion, not cancellation), with a graceful close and nothing thrown from the handler. A second collector of `records()` is refused. This is the hard gate for WP-1.4c4.
8. A refused message of a stranger and a removal of trust are different reasons for the owner, today both `RefusedLocally(UNTRUSTED_PEER)`. A Throwable of a dispatcher or of the store is recorded as the reason, not lost behind `ClosedLocally`. A throw from `acceptedUnfinishedTransfers` drops received records like the others.
9. A waiting answer (`SessionAnswers`) never delays a close.

Vectors: the closing records of `trust.json` 25, 28, 30 to 33 are asserted now, with every other case that this part decides; name file and numbers, decided and waiting.

## Part 1.4c3b: the limit of a stranger and the rule for sending

1. At most 16 control messages after `deviceHello` on a session from a device that was unknown at the responder's check, token sessions included, until it is bound to a transfer that this device has accepted. Every control message counts, delivered ones too; Ping and Pong do not. The 17th is not decoded: `limitExceeded` and a graceful close. Never for trusted devices and never for sessions that this device opened. How the session learns of the acceptance: the trust store lists the transfer as accepted before its `transferDecision` goes to the session.
2. Every sent message and chunk record is judged by purpose, direction and use, through the function that judges received ones, with the role swapped. Clipboard, call, alert and presence messages are `REFUSED` outside `presence`. Chunk records only from the initiator, on a session bound to a transfer or on `transferData`. An own `error` names no transfer other than the bound one. Pairing and code messages keep today's rule until WP-1.4c5. A table test over every message type, both roles and each use.
3. N4 of `reviews/WP-1.4c2b.md`, if it fits: the table of 4.9 as an exhaustive `when` over the message types.

## Part 1.4c3c: the registry

1. The registry takes a session inside the handover callback under its own lock. It throws there, without calling `close()` on the handshake, only when it is closing itself; for `duplicateSession` and `limitExceeded` it takes the handshake and closes gracefully with the `error`.
2. The rules of 4.7, at the registration and again when a `control` session becomes bound: `rebind` is one step with the binding. A session with file requests has no key. The replaced session ends with an abort, the loser between two initiators with `duplicateSession`; both sides compute the same survivor.
3. Limits of section 8: sessions for each peer, counted after the rules of 4.7; the 4 places of unknown devices and the one of a pairing token, free only when the session is closed and its consumer has received the end or has completed; at most 8 closing connections of strangers, refused ones included, one more evicts the one whose close was requested first.
4. A required admission point between the responder's check and `deviceHello`, for `limitExceeded` as the only record; its place is owned by the attempt and freed on every failure.
5. A removal of trust or a reset of the identity ends every session of the device and every attempt, also one that waits for the first record, by calling the close directly, never only `job.cancel()`.
6. The duties of the trust store as an executable contract test that WP-2 can run against the production store: one snapshot of generation, count and standing without a lock held during IO; the state changes before the notice; `subscribeRevocations()` registers at the start of `collect`, before any suspension; the stream never completes; reading the count of an unknown fingerprint creates no entry.

`OpenSession` stays without a production caller until part c. The listener, real sockets, `setSoLinger` and the pool size are WP-1.4c4; codes, tokens and pairing rates are WP-1.4c5.

## Tests

- Virtual time and the in-memory connection; no sleeps. Before a clock jump the test waits for the state itself. Each limit just before, at and after its instant, with the reason of the end, the records on the wire, and whether the socket ended with a reset.
- A peer that reads nothing, one that reads slowly, one that never ends its direction, one that floods Pings, one that ends first; each as a stranger and as a trusted device, for each kind of close.
- Races with real threads in many rounds: close, removal, writer failure, peer end and consumer cancellation at the same moment. Exactly one reason; nothing left open: coroutine, thread, cipher, socket, place.
- Planted defects only in a copy under `~/.cache/wdt-wp14c3<part>`, at least one for each point. Report caught of planted, escapes first.

## Acceptance

- `cd android && ./gradlew test`, `./gradlew lint detektMain detektTest ktlintCheck animalsnifferMain`, `./gradlew assembleLegacyDebug assembleModernDebug`, the style gate for each scope: no failure, with numbers. The session suite 20 times under CPU load. A flaky result is reported with its evidence, never rerun away.
- No git writes except intent-to-add; nothing large in `/tmp`; no planted defect in the checkout.
- Report under 35 lines: what was built; how long and with what memory a stranger holds a closing connection (computed); vector files and numbers; planted defects; what the next part needs; what a peer can still do; deviations; NEW DEPENDENCIES; SHARED FILE CHANGES PROPOSED; CHANGED PATHS.
