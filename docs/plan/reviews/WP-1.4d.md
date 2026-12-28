# WP-1.4d reviews

## Engineer round 1 summary (wdt-android-engineer, 2026-12-28): stopped at the size limit, not finished

- 948 changed lines against 900 (about 355 production). Orchestrator: cap raised to 1,150, nothing cut.
- Scope 1 to 3 written: three messages and `SasValue`, 35 types, a test that fails for an unlisted message file, one-use `SasResponder`, `SasInitiator` and `SasAwaitingReveal` started by `HandshakeResult.startSasExchange()`; old derivation gone.
- Tests pass: protocol 134, crypto 46, conformance 40. Codes 12, commitment checks 2 and 10, handshakes 6 with each role alone.
- Open then: layout findings of ktlint and detekt, planted defects, the full checks and release builds.
- Internal hooks in `src/main`, for WP-1.4b2 to forbid there: `HandshakeResult.startSasExchangeWith(SecureRandom)`, the `internal` constructors of `SasResponder` and `SasInitiator`, `SasCode.deriveBytes`.
- Difference from Rust: `startSasExchange()` works once for each result and not after `close()`; Rust gets this in WP-1.3p.

## Engineer round 2 summary (2026-12-29): acceptance passes

- 976 changed lines of 1,150, 30 paths. Full `./gradlew` acceptance and both release builds successful, style gate clean. Protocol 134, crypto 47, conformance 40 tests; 35 message types.
- Planted: 39 of 42 caught. Two gaps found and closed on the way (`reading` without the lock, the nonce wipe after a failed draw). The three survivors are call sites that skip `wipedAfter` (initiator nonce copy, responder nonce copy, code key material); no test reaches those local arrays without a new hook: for the reviewers to read.
- One more internal function: `ByteArray.wipedAfter` (production use intended).

## Code review round 1 (wdt-code-reviewer, opus, 2026-12-29): REQUEST_CHANGES

Blocking (style): `SasAwaitingReveal.kt:5-9` builds three `ByteArray` fields through a positional constructor; rule 6 wants a builder.

Non-blocking: three planted defects survive: (1) `HandshakeResult.kt:13` without `.copyOf()`, (2) `SasInitiator.kt:13-14` draws before the length check, (3) `SasValues.kt:19-21` attaches the cause; (4) a second hex writer in `SasValue.kt:28-35`; (5) the public `handshakeHash` is read by tests only; (6) for WP-1.4c: closing `HandshakeResult` or `SasInitiator` does not close a step already handed out, so the session must own and close the current step (4.4 rule 7).

Judgements: no path gives a code, reveal or nonce early, twice, after a mismatch or after `close()`; 5,000 race rounds on each of four steps with two callers and `close()`, never two results and no hang; the three `wipedAfter` sites are right by reading; the rest of the unwiped copies is accepted (they go to the peer, or D-06); own hash and role always used; all internal hooks are needed; one start for each result is right by 4.4 rule 1. All 12 codes recomputed in Python. 17 planted, 14 caught.

Directions: fix the blocking one and 1 to 5 now; 6 goes to WP-1.4c. The orchestrator confirms the diff by reading, as the reviewer suggests.

## Round 2 and confirmation (orchestrator by reading the code, 2026-12-29): APPROVE

`SasAwaitingReveal` has an `internal` builder, and the commitment is copied and checked before the nonce is drawn; one `toLowercaseHexadecimal()` in `core/protocol`; `handshakeHash` is `internal`; survivors 1 to 3 are caught now (engineer's report: 41 of 44 planted, the 3 left are the `wipedAfter` call sites that the reviewer read). 1,027 lines of 1,150, 32 paths; tests 134, 47 and 40, static checks, release builds and style gate pass.
