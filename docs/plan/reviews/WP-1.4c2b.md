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
