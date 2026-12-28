# WP-1.3o reviews

## Engineer report summary (wdt-rust-engineer, 2026-12-28): code complete

- 1,333 changed lines against 1,000 (479 production, 854 test). The engineer did not stop at the limit. Orchestrator: accepted, the surplus is tests that the brief asks for.
- Workspace: 775 passed, 0 failed, 0 ignored; the four suites of WP-1.2s are green. Session tests 20 of 20.
- Built: the three messages (`SasValue`, redacted `Debug`), consuming exchange types in `wdt-crypto`, family `CodeExchange` (control only) with directions and no `_` arm, the harness steps, N2 (Windows keepalive test) and N3 (`unsafe` location guard), a guard that only dev-dependencies enable `test-support`.
- `SessionConnection::start_sas_exchange()` instead of a getter for the hash: the seed holds its own hash and role and has no public constructor.
- Cases: messages 479 in 39 files, codes 12, commitment checks 2 and 10, handshakes 6, decided trust 45 (not 43: the harness now decides `sasMessage` and `shownCode`), pairing 21. `sendSas` covers `sasNonce` only, because the harness is always the initiator.
- Planted 15 of 15. clippy Linux and msvc (`CARGO_FEATURE_PURE=1`), fmt, deny, fuzz build, style gate clean.
- Until WP-1.3p and WP-1.3q a peer can have the three messages delivered any number of times and in any order on a bound control session from the right side; no production code consumes them.
- Open: `start_sas_exchange` can be called repeatedly (WP-1.3p); only `wdt-crypto` wipes nonces, `SasValue` and encoded records do not; the Windows tests never ran.
