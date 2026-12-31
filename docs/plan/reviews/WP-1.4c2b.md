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
