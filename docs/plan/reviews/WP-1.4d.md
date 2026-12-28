# WP-1.4d reviews

## Engineer round 1 summary (wdt-android-engineer, 2026-12-28): stopped at the size limit, not finished

- 948 changed lines against 900 (about 355 production). Orchestrator: cap raised to 1,150, nothing cut.
- Scope 1 to 3 written: three messages and `SasValue`, 35 types, a test that fails for an unlisted message file, one-use `SasResponder`, `SasInitiator` and `SasAwaitingReveal` started by `HandshakeResult.startSasExchange()`; old derivation gone.
- Tests pass: protocol 134, crypto 46, conformance 40. Codes 12, commitment checks 2 and 10, handshakes 6 with each role alone.
- Open then: layout findings of ktlint and detekt, planted defects, the full checks and release builds.
- Internal hooks in `src/main`, for WP-1.4b2 to forbid there: `HandshakeResult.startSasExchangeWith(SecureRandom)`, the `internal` constructors of `SasResponder` and `SasInitiator`, `SasCode.deriveBytes`.
- Difference from Rust: `startSasExchange()` works once for each result and not after `close()`; Rust gets this in WP-1.3p.
