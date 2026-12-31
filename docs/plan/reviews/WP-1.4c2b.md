# WP-1.4c2b reviews

## Engineer report, 2026-12-31 (summary)

Built: scope points 4, 5 and 8 of the brief and the binding deadline of 10 s from the end of the `deviceHello` exchange; control messages decoded from the frame range; subscribe first, compare second; comparison before each received and queued record and before the hand-over; a trust end drops received records. `OpenSession` is internal, with no caller outside `opened/` and the tests. 1,497 changed lines, 39 paths in `android/core/session/`, `android/core/protocol/` and `session/build.gradle.kts` (`api(project(":core:eventstream"))`).

Results: 546 tests, 0 failed, 0 skipped (session 179, protocol 138); static checks, both debug builds and the style gate clean; session suite 20 of 20 under load. No instrumented tests. Planted defects: 47; 42 caught, 3 escaped, 2 did not compile; the 5 reworked are caught.

Vectors: records.json 39 decided, 42 wait; stream-order.json 42 wait; frames.json 7. trust.json 19 decided (whole: 0, 1, 3, 4, 6, 9, 12, 15, 35, 36, 40 to 42; end reason only, the closing record waits: 25, 28, 30 to 33), 41 wait.

Memory: trusted 2,359,026 B plus 65,519 B for each suspended `send()`; stranger 0.19 MiB, 1.31 MiB when the local consumer queues 16 full records (computed from wire sizes). Measured on JVM 17: a dense `resumeState` keeps 196 KB decoded from 65.5 KB, so 16 queued can take 3.0 MiB, not the 1 MiB of ARCHITECTURE.md section 4; one decode can allocate 2.5 MB of garbage.

Points for the architect, before the reviews:

1. Scope point 8 of the brief against PROTOCOL.md 4.3, 4.4 rule 6 and trust.json case 31: on token, pairing-screen and named-transfer sessions a first code message (on named-transfer sessions also a `pairingRequest`) gets `untrustedPeer` and a close; everywhere else `unexpectedMessage`. The engineer followed PROTOCOL.md.
2. Rust differs from the specification, Kotlin follows the specification: `transferCancel` on `presence`; the cancel that answers the `clipboardFilesRequest` of the initiator on `control`; a request on a `control` session bound to a transfer.
3. Gaps in the specification, Kotlin follows Rust: `error` is delivered before the check of the first message; chunk records have no direction check. The record vector "2 bytes, the shortest body" is a valid record but ends as `protocolViolation` at the structure step.
4. A session remembers only its latest 16 file requests; the set was unbounded and the specification gives no number.
5. An unknown device under visibility `everyone` can have a `clipboardFilesRequest` delivered: 7.11 step 2 has the source answer it, the table in 4.3 does not list it.
6. The memory of decoded records in the inbound queue, see above; D-89 point 4 leaves it to WP-1.6.

Other deviations: with a full outbound queue the reader waits to send an answer, where Rust ends with `writeStall`; the restart of silence after a writer failure that cancels such a wait has no test. A peer can send unsupported or malformed messages on a restricted session and is answered, not closed; the binding deadline bounds it. Offer rates and undecided offers are not limited here.

Demands for 1.4c3: closing records (`transferCancel`, then `error untrustedPeer`), the `error` record of a refusal, graceful close at a missed deadline, the buffer rules of D-89 at a close; a production trust store that publishes `subscribeRevocations`; consumers ask `isTrustRemoved` before lasting effects; registry; the consumer that never collects.

Process: auto mode refused the engineer one combined command, which held the rename of `SessionReaderParts.kt` to `ReaderDependencies.kt` and the deletion of its copy; it did not retry, so the file keeps its name and `~/.cache/wdt-wp14c2b` remains. Against the brief it ran `git rm --cached` once, on a test file of its own that it had added with `git add -N` and dropped; nothing is left of it.

## Architect, 2026-12-31: D-96 (64a6710), label unchanged

1. The brief was wrong, the engineer right. `unexpectedMessage` for a first `pairingRequest` is a stand-in until 1.4c5, acceptable only while no shipped code opens sessions.
2. The specification is confirmed in all three places; Rust changes (WP-1.3v).
3. `error` never counts as the first message, lifts no restriction and does not stop the 10 s; an `error` that names a transfer its session is not bound to is dropped. A side that opened the session answers a chunk record with `protocolViolation`.
4. No session remembers file requests; a session with file requests delivers every `transferCancel`, and the clipboard service decides.
5. The session refuses a first `clipboardFilesRequest` of an unknown device, also under `everyone`: `untrustedPeer` and close.
6. The budget holds, its text was incomplete: dense `resumeState` keeps 4.1 times its wire size (measured on JVM 17). WP-1.7 measures API 19, WP-1.6 measures Rust.

Changes for the Kotlin code of this package:

- A1 `SessionBinding`: replace `MAXIMUM_REMEMBERED_REQUESTS` and `requestedTransfers` with a flag "carries file requests"; with it set, take every `TransferCancel` and no other transfer message.
- A2 `SessionGuard.judge`: new `Verdict.Ignore` for an `ErrorMessage` whose `transferIdentifier` is set and is not `boundTransfer`, malformed errors included, which pass through `place`.
- A3 `SessionGuard`: refuse with `UNTRUSTED_PEER` a `ClipboardFilesRequest` on an unbound session with scope `UNKNOWN_VISIBLE_TO_EVERYONE`.
- A4 `SessionGuard.requireAllows`: the role `INITIATOR` is a violation for every chunk record.
- A5 tests: drop "remembers only its latest requests"; a cancel with another identifier is delivered; the request of the stranger ends with `untrustedPeer`; the dropped `error`; chunks to an initiator on `control` and on `transferData`.

For 1.4c3: the duplicate rule of 4.7, no key for a session with file requests.

## Engineer report after D-96, 2026-12-31

A1 to A5 applied as written, each with a test and a planted defect, all caught. A3 also refuses a request that follows a refused message, a little wider than "first". The missing test for the silence after a writer failure is there (a one-thread watchdog held while the writer fails); when the watchdog runs first, the session ends at once, as for a blocked delivery. 548 tests, 0 failed, 0 skipped (session 181, protocol 138); static checks, both debug builds and the style gate clean; session suite 20 of 20 under load. 1,557 changed lines, the same 39 paths, vector counts unchanged.

## Code review, round 1, 2026-12-31: REQUEST_CHANGES

S = `android/core/session/src/main/kotlin/com/revik/wdt/session`, T = the same under `src/test`, P = `android/core/protocol/src/main/kotlin/com/revik/wdt/protocol`.

Blocking:

- B1 `S/opened/SessionReader.kt:138-143, 152-157` with `SessionWatch.kt:66`: a writer failure while the reader waits for room for an answer can lose readable last records. `pauseSilence()` serves both blocked delivery and a waiting answer, so `writerFailure != null && silentSince == null` ends the session at once if the watchdog runs before `restartSilence()`. This breaks the rule of the brief "reading goes on for at most 5 s after it"; section 5 rule 3 allows the immediate end only while a received record waits for room. Reproduced: 16 records queued, writer stuck, one `transferPause` to answer, then the write fails. A record sent afterwards was lost in 12 of 60 rounds with a real watchdog thread, and in 10 of 10 with the default dispatcher of the rig. Without the waiting answer it arrived. In practice this can lose a last `untrustedPeer`, which 4.10 rule 5 needs. Fix: track "delivery is blocked" separately from "silence is paused" and use only the former in the immediate end; a waiting answer gets the 5 s. `T/opened/PlaceRulesTest.kt:206` holds the watchdog back, so it proves only the lucky order; also test the order where the watchdog runs first.
- B2 missing tests for a binding rule. The brief asks for a stranger sending Pings without pause against (a) the binding deadline, (b) a trust removal, (c) a close; the review of 2a asks for (a) again. Only (c) exists (`T/opened/ThreadsTest.kt:118`). trust.json 36 sends one Ping every 2.5 s, which is no flood. A probe shows the code is right. Add (a), and (b) with the notice delivered and lost.

Non-blocking (N1 to N3 in this round):

- N1 `S/opened/OpenSession.kt:127`: if the trust view throws in the comparison at the opening, the exception leaves `supervise()`, cancels the scope of the caller and is uncaught (reproduced), and the recorded reason is `ClosedLocally`. Reader, writer and `SessionTrust.watch` turn the same throw into a typed end. Do that here too, with a test. `records()` line 95 also throws into the consumer.
- N2 `T/opened/TrustScenarioTest.kt:40-48`: `play` silently ignores expectations it does not know. `noMessage` of case 40 is not checked, and 41 and 42 never check that the first offer was delivered; the answer they read could belong to that offer. Fail on unknown expectation members, assert `noMessage`, and check delivered items and unread records at the end. The 19 are otherwise decided; in 0, 1, 3, 4, 6, 9, 12, 15 this layer decides only that the session stays open and answers a Ping.
- N3 `S/opened/OpenSession.kt:74`: `noteSent` must come before queueing, or a fast answer is `unexpectedMessage`. Moving it after queueing escaped all 181 tests. Add a test. A `send` cancelled while waiting for room leaves the session bound to an offer that never went out; decide or name this.
- N4 `S/opened/MessagePlace.kt`: complete against 4.9, readable and tested as a table, but a new `ControlMessageType` silently becomes "not carried, either direction"; Rust uses an exhaustive match. An exhaustive `when` per type giving purposes and direction, at the latest in 1.4c5.
- N5 `S/opened/SessionReader.kt:54-57, 76-78`: the reader knows the record layout (`frame[0]`, two constants made public) and has a dead `Record.ControlMessage` branch. Let `RecordCodec` return a control record that refers to its range, as `DataSegment` does.
- N6 `P/message/ControlMessageDecoder.kt:13`, `P/json/Utf8Text.kt:20`: the range parameters have no test in `core/protocol`. One test with foreign bytes around the body, plus a range outside the array.
- N7 `S/opened/SessionGuard.kt:75-83` passes `WITHOUT_TRANSFER` for an initiator, which is not what it means; `permitsSending(null)` means "a chunk". Name both cases. `SessionWatch.kt:15`: replace the public `var bindingEndsAt` with a function such as `bindingCompleted()`.
- N8 `S/opened/SessionReaderParts.kt`: "Parts" names no responsibility. Better `SessionQueues.kt` and `ReadingChecks.kt`, one type each, or `ReaderDependencies.kt`. `SessionReader` is at 199 lines; move the answering out before 1.4c3 adds to it.
- N9 `api(project(":core:eventstream"))` is right; propose the line for ARCHITECTURE.md sections 2 and 10.

Found right: subscribe before compare, compare for each received and queued record and last before `emit`; the first reason wins; reader and writer cannot block each other for good; D-96 points 2, 3, 4, 6 and 7 as decided, point 1 with its stand-in; `OpenSession` has no production caller. 21 planted defects, 20 caught, 1 escaped (N3).

Demands:

- 1.4c3: `subscribeRevocations()` registers at the start of `collect`, before any suspension (no `flowOn` or `channelFlow`): a duty of the trust store, tested on the production store. Closing records for `RefusedLocally` and trust ends; graceful close at the binding deadline; assert the closing record in trust.json 25, 28, 30 to 33. A waiting answer must not delay a close. `rebind` in one step with binding.
- 1.4c4: at least two blocking threads for each session; test an answer that waits while the pool is full.
- 1.4c5: replace the stand-in and its test; move the deadline from binding to the pairing timer; pairing and code messages in the table with directions; limit which pairing messages may be sent (today all are); trust.json 23, 24, 27, 39.

## Security review, round 1, 2026-12-31: REQUEST_CHANGES

No way found for any standing to get a disallowed message delivered. Evidence: `SessionGuard` against an own oracle of 4.3 and 4.9, 14 standings, 1.68 M judgements, 0 differences; 400,000 mutated bodies decoded in place among foreign bytes, 0 differences from a separate array; 10 planted defects, 8 caught, 2 escaped (SB2). Not run: real sockets, API 19, lint, Rust.

Blocking:

- SB1 (= N1, more severe than recorded) `S/opened/OpenSession.kt:127, :95`, `S/opened/SessionTrust.kt:12-20`: a trust store that throws at the opening leaves `supervise()` uncaught, which on Android normally kills the process (inferred). No way found for a peer to force it. In `records()` the raw exception, message included, reaches the consumer (reproduced). Fix in one place: `endsSessionIfRemoved()` catches the Throwable, calls `endDroppingReceived(sessionFailureOf(thrown))` and returns true; `isTrustRemoved` returns true on a throw. Plain `end`, as the reader does now, keeps received records. One catch around `supervise()` as well. Test opening, reader, writer and `records()`.
- SB2 two missing tests, the code is right, `S/opened/SessionGuard.kt:60-66, 103-113`: (a) pairing screen open: `pairingRequest` (answered), then `transferOffer` ends with `untrustedPeer`; (b) `everyone`: `transferPause` (answered), then `clipboardFilesRequest` ends with `untrustedPeer`.

N3 decided: the binding stays. A cancelled `send` may have gone out (reproduced: the offer was on the wire although `send` threw `CancellationException`), so the binding is never undone; a cancelled `send` of a binding message means "unknown whether sent", and the owner closes the session. Test it.

The fix proposed for B1 is safe if trust, binding deadline and close still end the session at once during the 5 s.

Non-blocking:

- SN1 `S/opened/OpenSession.kt:73`, `SessionGuard.kt:91`: `noteSent` drops the result of `takes`; a second offer on a bound session returned QUEUED and went out. Return `REFUSED` for a transfer message or file request that does not fit the use of the session.
- SN2 `S/opened/SessionTrust.kt:20-28`: a revocation stream that completes normally stops the watch silently; an idle session then ends only at its next own Ping, 30 s later. Treat completion as a failure of the store.
- SN3 `S/opened/OpenSession.kt:43-46`: the 10 s mix the instant of the handshake with a clock passed separately. Take the clock from the handshake.

On D-96:

- D1 (before WP-1.3v) point 7 and PROTOCOL.md 4.3 say "as the first message"; read literally, a stranger sends `transferPause` first and its request then reaches the clipboard service. Say "while its session has no use". Kotlin does this already. Add a case to section 11 item 20.
- D2 (gap) no limit on answered messages for strangers. Proposal: after 16 answered or ignored messages without a use, `limitExceeded` and close; a rate after binding. Measured: a dense 64 KiB body takes 1.2 to 1.9 ms and up to 3.2 MB of garbage on a desktop JVM; 12-byte unsupported messages drew over 60,000 answers in about 1 s; the 10 s end still came within 4 ms.
- Points 1 to 6 are safe; point 6 only if the clipboard service matches by peer fingerprint and identifier and touches only pending requests and `files` transfers started for one.

Safe to commit after SB1, SB2, B1 and B2, because nothing in shipped code opens a session. Before that happens: 1.4c3 to 1.4c5, the production trust store, FU-105 with the API 19 measurement.

Demands:

- 1.4c3: the trust store gives generation, count and standing from one snapshot, without a lock held during IO, changes state before it publishes, and never completes its stream. Tell a refused first message from a trust removal, both now `RefusedLocally(UNTRUSTED_PEER)`. After a peer end, a removal drops records but the reason stays `PeerClosed`; consumers must ask `isTrustRemoved`.
- 1.4c4: one clock for handshake and session. A stranger lifts the 10 s with a `transferCancel` for a random identifier, so the consumer must answer and close (7.3 step 8), or Pings hold one of 4 places for good. Before a session has a use, act on an `error` only on sessions this device opened. Offer rates and undecided offers must be in before any listener runs.
- 1.4c5: keep both SB2 tests with the real `pairingRequest`; compare the token in constant time; restrict which pairing messages each side may send, `pairingResult` true above all; a token session never carries an offer, also after pairing succeeds.
- WP-1.3v: FU-147 (f) reads "while the session has no use"; `has_received_first_message` in `session_guard.rs` is set by an answered message too, so a check there would be bypassed (read, not run). Drop foreign `error`s before delivery, malformed ones included. Mirror the SB2 tests.

## Engineer report, fix pass 1, 2026-12-31

- B1: new `SilenceClock` separates "delivery blocked" from "paused"; only the first ends at once. Tests with the watchdog first and the reader first; close, removal and binding deadline inside the 5 s.
- B2, SB2: tests only. N2: unknown members fail; `noMessage`, delivered items and unread bytes are asserted. N3: order and cancelled `send`. N6: range test. N7 done. N8: `SessionAnswers` holds the answering.
- SB1: `SessionTrust` turns a throw into a typed end that drops records; `isTrustRemoved` is true; a failing revocation stream drops too; catch around `supervise()`. Tests: opening, reader, writer, `records()`, stream, refusing dispatcher.
- N5: `Record.ControlMessage` refers to its range. This also fixed a defect of this package that no review had named: the decode in place skipped the record limits, so a control body of 0 or 1 byte was not `protocolViolation`.
- SN1: `REFUSED`, `presence` exempt; it applies to the responder too, which gets `REFUSED` for any transfer message before its session has a use. SN2: a completed stream is a failure of the store. SN3: the session takes the clock of the handshake; the builder has no `clock()`.
- Plants: 18, all caught in the final form; 2 escaped first (the exemption of `presence`, a clock 5 s ahead) and got better tests.
- Results: 562 tests, 0 failed, 0 skipped (session 193, protocol 140); static checks, both debug builds and the style gate clean; session suite 20 of 20 under load. 1,979 changed lines, 45 paths, vector counts unchanged.
- Limits named: (1) when a dispatcher refuses work, the new catch only keeps the scope of the caller alive; the reason stays `ClosedLocally`. (2) A throw from `acceptedUnfinishedTransfers` in `SessionGuard` ends through the reader, typed, but keeps received records.
- Not done, as agreed: N4 (1.4c5), N9, D1, D2 (architect), the file name of N8 (owner).

## Code review, round 2, 2026-12-31: REQUEST_CHANGES (one new defect)

Fixed and confirmed: B1 (own probe: 0 of 200 rounds lost the record with a real watchdog thread, 12 of 60 before; 0 of 10 with the watchdog first; "reader first" read and run from the engineer's test), B2, N2, N3, N5, N6, N7, the answering of N8. No new race found between watchdog and reader. The catch around `supervise()`, SN2 and SN3 are right. Session 193 and protocol 140 tests executed afresh, 0 failed.

- B3 (blocking) `S/opened/SessionGuard.kt` `takesIntoUse` with `SessionBinding.kt` `takesRequest`, new with SN1: `takesRequest` ignores `mayBind`, so on a `control` session that the peer opened, our own `clipboardFilesRequest` returns `QUEUED`, goes out and sets the use to file requests; the next `transferOffer` of the peer then gets `unexpectedMessage` (reproduced). 4.7 rule 3 and 4.9 allow that request only on a session this device opened. Fix: judge sending like receiving, for transfer messages and file requests with `isInItsPlace(message, isFromInitiator = role == INITIATOR)`; that also refuses wrong directions, such as a `transferOffer` of a responder on a bound session, `QUEUED` today (reproduced). Test: the request of the responder is `REFUSED` and the offer of the peer is still delivered.
- N10 `S/opened/SilenceClock.kt:18`: removing `isDeliveryBlocked = false` escaped all 193 tests. Test: block delivery, take the record, fail the writer, a later record still arrives.
- N11 `S/opened/SessionAnswers.kt:31`: removing `silence.pause()` also escaped. Test an answer that waits past the silence time while the writer makes progress, or drop the pause if it is not wanted.
- N12 `P/record/RecordCodec.kt:70`: `encode` goes through the lazy `body`, one more copy of up to 64 KiB for each sent message. Copy from `bodyArray` and its range.
- N13 `HandshakeDeadlines.milliseconds()` and `HandshakeWire.currentMilliseconds` are redundant. Use `wire.clock.milliseconds()`.

SN1 is right for a responder: 4.9 gives it no transfer message before the session has a use; `presence` is exempt and `error` stays allowed.

The limits named by the engineer are acceptable now and go to 1.4c3: (1) record the thrown failure instead of `ClosedLocally` when a dispatcher refuses work; (2) a throw from `acceptedUnfinishedTransfers` drops received records like the others, with the snapshot of the store.

Correction to the engineer's note on N5: in a session a control body of 0 or 1 byte failed in the parser as `protocolViolation` as well, so the skipped record limits look like a layering fault, not a wrong end.

## Engineer report, fix pass 2, 2026-12-31, and confirmation of the code review by diff

- B3: sending goes through the same place rule with the role of this side. Tests: a responder's request is `REFUSED` and the peer's offer is delivered; a responder's offer on a bound session is `REFUSED`; a table for sending over every message type in 10 cases of role, purpose and use. N10, N11 (pause kept, with a test: section 5 rule 1 names the received queue, its reason and section 8 cover a waiting answer too), N12, N13 done.
- Flaky result, reported by the engineer: runs 3 and 5 of the first 20 under load failed in the new test of N11 (`the pipe did not move`). Cause in the fixture: `BytePipe.read` did not wake a blocked writer after taking bytes; one line added in `InMemoryConnection.kt`, then 3 x 400 rounds under load passed. Evidence in `~/.cache/wdt-wp14c2b/evidence-pass2/`.
- 566 tests, 0 failed, 0 skipped (session 197, protocol 140); static checks, both debug builds, style gate clean; session suite 20 of 20 under load on the final code. 2,083 changed lines, 46 paths. Plants for B3, N10 and N11 caught.
- Seen, not changed: sent chunk records are not judged by role or use, and message types other than transfer messages and file requests are queued on any session that is not for pairing only.

Orchestrator, by diff: B3 (`SessionGuard.takesIntoUse` calls `isInItsPlace` with the own role), N12, N13 and the fixture line are as the reviewer asked. The code review counts as APPROVE with this; N10 and N11 rest on the engineer's plants.

## Security review, round 2, 2026-12-31: APPROVE

Safe to commit while no shipped code opens a session. SB1, SB2, SN1, SN2, SN3 and N3 confirmed by probes (the writer path of SB1 by reading). During the 5 s of B1 a removal, a lost notice, a throwing store, the binding deadline and a close each ended the session at that instant. Oracle: 1,156,175 judgements for receiving and 578,011 for sending, 14 standings, 0 differences. 400,000 mutated bodies, 0 differences, frame unchanged. 400 rounds of removal against traffic without an unexpected reason. 10 planted defects, 10 caught. Session 197 tests run afresh, protocol 140 possibly from the build cache, 0 failed. Three probes of the reviewer failed first and were corrected; no product or project test failed. Not run: real sockets, API 19, lint, the full Gradle suite.

Open, acceptable now: the throw from `acceptedUnfinishedTransfers` is harmless until 1.4c3; sending is not judged for other message types and for chunks (`SessionGuard.kt:87-98`, `OpenSession.kt:69-76`): no peer can trigger it, but today `send(clipboardItem)` or a phone alert on a `control` session with a stranger is `QUEUED`, and the peer has the content.

New demands:

- 1.4c3, before 1.4c4 wires a listener: judge every sent message by purpose and direction, `error`, pairing and code messages apart. Clipboard, call, alert and presence messages are `REFUSED` outside `presence`, with a table test over all types. Sent chunks only from the initiator, on a session bound to a transfer or on `transferData`. An own `error` names no transfer other than the bound one.
- 1.4c5: the same rule for sent pairing and code messages, by role, use and step.
- 1.6 and 1.7: a chunk record names no transfer, so the driver ties each session to its transfer, with a test.
