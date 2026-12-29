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
