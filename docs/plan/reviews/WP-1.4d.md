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
