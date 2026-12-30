# WP-1.4c1b2 reviews

## Engineer report summary (wdt-android-engineer, 2026-12-29): complete

- 1,462 changed lines (1,226 added, 236 deleted). Built: the first record both ways (frame of 17 to 4,113 bytes checked on the header, phase deadline only, version equal to the selected one), trust compared before `deviceHello` and before the return, `EstablishedHandshake` handed over through `exchange(takeOver)`, a wiped key pair copy for each handshake, the preamble refusal of 4.1 rule 4, `RecordCodec` range decode, `FirstRecord` result. A decryption failure maps to protocol violation.
- All 74 limit cases decided: 36 + 16 (crypto) + 22. Planted 38 of 38; the first pass showed two gaps in tests (revoked then trusted again; initiator keeping its key copy), fixed.
- `./gradlew test --rerun-tasks` 459 tests, 0 failed, 0 skipped (session 94, protocol 136, crypto 81, conformance 40); static checks, four assembles, `checkLicenses`, dex report (one dex, 8,078), style gate clean. Emulators left to CI.
- On record: 17 of 93 session tests failed in the first run, one fixture error. A race in `PreambleRefusalTest` and four older tests (the end read right after the test clock moved, before the watchdog had armed the new wait; 27 of 6,000 rounds late), fixed with `awaitEnding()`; test timing only.
- Rust differs: no comparison of trust before its `deviceHello` or before the return; the preamble refusal (WP-1.3u); no wiped key copy (WP-1.3u).
- For 1.4c2: `EstablishedHandshake` holds `connection` and `ciphers`, its `close()` is a plain close; `admission` carries scope, standing, token, generation, count; no subscription yet; `takeOver` runs on the caller's dispatcher and must not block.
- A peer can still: hold a connection refused in the preamble, or one that waits for the first record, for up to 10 s, a refused one after the handshake about 20 s; cause X25519 work; open any number of parallel handshakes (1.4c4).

## Code review round 1 (wdt-code-reviewer, opus, 2026-12-29): REQUEST_CHANGES, no defect in production code

M = session main `com/revik/wdt/session`, T = session test `.../session/handshake`.

Blocking (tests):

- B1 T/InMemoryConnection.kt:117: `awaitEnding()` waits 60 s, as long as the guard of `BytePipe`, which then ends the read itself, so a missing end looks like a close; the cancelled case of HandshakeRefusalTest.kt:164 hides the guard's error. With the timer after a cancellation removed (HandshakeAttempt.kt:73, the defect of SB2) all 94 tests pass, in 125 s. The wait ends clearly before the guard (`GUARD_SECONDS / 2` catches it), or a fired guard fails the test.
- B2 M/handshake/AttemptOwnership.kt:55: deleting `ensureOpen()` in `complete()` passes all tests. Test both roles: after the peer waits for the first record, `onStandingOf` calls `attempt.close()`, the hello arrives: `ClosedLocally`, "aborted".
- B3 T/HandshakeExchangeTest.kt:55 for EstablishedHandshake.kt:35: deleting `handshakeResult.close()` passes all tests. Close a result whose exchange was never started, assert `CryptoFailure.CLOSED`.

Non-blocking:

- N1 SecuredHandshake.kt:51: `isStranger` replaced by `false` survives: add an unknown responder peer to "before the deviceHello is sent".
- N2 AttemptOwnership.kt:56: deleting `requireInTime()` survives: test the phase end during the last comparison.
- N3 SessionFailureMapping.kt:7: `NonceExhausted` and `TransportCipherDisabled` map to a protocol violation in Rust and section 5; Kotlin gives `Cryptography`. Needed in 1.4c2.
- N4 T/HandoverTest.kt:38 loops forever when no handover happens; lines 70-71: two parameters that no caller sets.
- N5 T/FirstRecordTrustTest.kt: tied to the third read of the generation.
- N6 EstablishedHandshake.kt:13: the constructor takes its builder and reads role and admission back; pass them as parameters.

Answers: first record, handover, trust, `copy()`, preamble and range decode are right. Traps for 1.4c2 and 1.4c3, both shown: (a) `scope.launch { }` in the callback on a cancelled scope never runs, so connection and keys stay open: start it so that it always runs, or close on failure; (b) `attempt.close()` during or after the callback does nothing: the registry takes the session in the callback under its own lock and checks there whether it is closing. `RecordCodec.decode` copies the payload of a `DataSegment` of up to 64 KiB: 1.4c2 needs `RecordCodec` and `Record` in its scope.

Session 94, protocol 136, crypto 81, conformance 40: 0 failed; the session suite 6 of 6 under full load. Planted 28, caught 23, the five survivors are B1 to B3, N1, N2.

## Security review round 1 (wdt-security-reviewer, opus, 2026-12-29): REQUEST_CHANGES, one small production change

- SB1 HandshakeAttempt.kt:50 with EstablishedHandshake.kt:32, pinned by HandoverTest "a callback that throws has its result closed": when `takeOver` fails, a stranger's connection gets a plain close with the own `deviceHello` unread. Once 1.4c2 or 1.4c3 throw there, a stranger could repeat that under new keys, and the system keeps each unsent `deviceHello` for minutes outside every limit (section 5 rule 8, section 10). In `handOver`, on any Throwable: abort the connection first, then close the result, rethrow the original. Test an unknown and a trusted peer: "aborted", ciphers and `HandshakeResult` closed. `EstablishedHandshake.close()` may stay plain when its contract says that the owner chooses.
- SN1 SecuredHandshake.kt:55-56: swapping the trust comparison and the version check passes all tests. Test: trust removed and a wrong `protocolVersion` together.
- SN2 SecuredHandshake.kt:53: `localDeviceHello.protocolVersion` comes from the caller and is never compared with the selected version. Refuse it in `build()`.
- Agreed with B1 to B3 and N1 to N6; for N6 keep `withoutOfferedToken` in the constructor.
- Held: 6,000 hostile first records in both roles, 12,000 races of cancel, close, removal, reset and the 10 s around the first record, an `Error` from the trust view; at most 8, 32, 320 and 4,113 bytes before a check; range decode, texts, preamble refusal. Not tested: real sockets, API 19.

Demands:

- 1.4c2: the owner decides reset or plain close at every end (a stranger always gets a reset, also when the peer ended first). Subscribe, compare, then before each record. For `transferData` ask again whether the transfer is still accepted and unfinished. An admitted token means pairing only, whatever the scope. N3.
- 1.4c3: (1) a required admission point between the responder's check and `deviceHello`, for `limitExceeded` as the only record (section 8, Rust `responder_handshake.rs:127-134`); its place is owned by the attempt and freed on every failure. (2) The registry takes the session inside the callback under its lock and throws when it is closing. (3) The eviction call of 1.4c1b1. (4) A removal also ends attempts that wait for the first record.
- 1.4c4: `takeOver` runs on the caller's dispatcher and is not covered by the watchdog: a full hand-over queue must not block in it, and the pending place is kept until the session is queued or the socket is closed. The accept loop survives a raw Throwable. Test SB1 over TCP with a peer that takes no data. `isServing` is read when the connection is accepted, not at `build()`.
- 1.4c5: token and pairing screen are checked again in the step that uses the token.
- Trust store: `copyStaticKeyPair()` under the lock of the reset, the new key before or with the new generation (duty 3).

For wdt-architect: section 5 does not say how a session closes between "established" and "taken by its owner". Proposed: a session that no owner took is an abort; the graceful close of 4.6 (consumer gone, sessions waiting in the queue) keeps the reset for strangers.

## Directions for the fix pass (orchestrator)

B1 to B3, N1, N2, N4 to N6, SB1, SN1, SN2 now. N3 in 1.4c2. Cap 1,750 changed lines, deletions included.

## Fix pass report summary (wdt-android-engineer, 2026-12-30): complete

- B1 to B3, N1, N2, N4 to N6, SB1, SN1, SN2 fixed; 1,609 changed lines. The first engineer had written all eleven before the session was lost; the second verified them and rewrote SB1 in `HandshakeAttempt.handOver` with `use`, because `addSuppressed` failed `CoreSuppressionTest` of build-logic.
- Named defects planted again and caught: B1 `HandshakeRefusalTest` (guard now fails the test), B2 and N2 `FirstRecordTest` "close or the end of the phase during the last comparison", B3 `HandshakeExchangeTest` and `HandoverTest`, N1 and SN1 `FirstRecordTrustTest`, SN2 `FirstRecordTest`, SB1 and N4 `HandoverTest`. No plant for N5 and N6.
- `./gradlew test --rerun-tasks` 461 tests, 0 failed, 0 skipped (session 96, protocol 136, crypto 81, conformance 40); static checks and both debug assembles pass; style gate clean; session suite 10 of 10 and 6 of 6 under load.
- Not run in this pass: `checkLicenses`, dex report; emulators and API 19 left to CI; real sockets in 1.4c4.
- Proposed for ARCHITECTURE.md section 4: an established handshake belongs to the owner that took it over, and the owner chooses the end; `close()` is a plain close; when taking over throws, the session layer aborts, closes the result and rethrows.

## Code review round 2 (wdt-code-reviewer, opus, 2026-12-30, narrow confirmation): APPROVE

- No blocking and no non-blocking findings, no regression from the fix pass. B1 to B3, N1, N2, N4 to N6, SB1, SN1, SN2 confirmed; every one except N5 (by reading) with a defect planted alone in a copy and caught. N3 stays for 1.4c2.
- `handOver`: aborts first, closes the result also when the abort throws, rethrows the original, does nothing extra on success; six planted variants caught.
- B1 guard: all 13 suites with pipes use it; with the guard cut to 1 s and a pause after each test 96 of 96 pass, so no new timing sensitivity.
- Session suite 96 tests, 0 failed. Not verified: the full `./gradlew test`, lint, assembles, `checkLicenses`, dex report, API 19, real sockets.
- Cleanup for the owner: `~/.cache/wdt-review14c1b2-round2`.

## Security review round 2 (wdt-security-reviewer, opus, 2026-12-30, narrow confirmation): APPROVE

- SB1, SN1 fixed; SN2 fixed for version 1. Eight planted defects, all caught by the project's tests; own probe with 5 throwables in both roles and 6,000 races of a throwing owner against cancel and close (4,409 reached the callback). No path found where a stranger gets a plain close or keys stay open, except in theory an out-of-memory error in the first allocations of `handOver`; no change required.
- Non-blocking, before 1.4c2 starts: record in ARCHITECTURE.md that the owner chooses the end and that `EstablishedHandshake.close()` is plain (the plain close was accepted on that condition). For wdt-architect also: PROTOCOL.md section 5, a session that no owner took ends with an abort.
- Non-blocking, for whoever adds protocol version 2: `Preamble.kt:33` compares with the highest version, not the negotiated one; the hello must then be derived from the selected version.
- Addition to 1.4c3 demand (2): a registry that refuses inside `takeOver` throws without calling `close()` on the result first, otherwise the plain close comes before the abort and SB1 is back.
- Not verified: real sockets, API 19, Windows, full test, static checks, assembles.
- Cleanup for the owner: `~/.cache/wdt-sec14c1b2-round2`.
