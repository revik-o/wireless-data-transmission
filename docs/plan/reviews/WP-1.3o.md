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

## Code review round 1 (wdt-code-reviewer, opus, 2026-12-28): REQUEST_CHANGES

Blocking: `noise_session.rs:23-24`: no test ties the exchange to the session's own handshake hash. With a hash of zeros on both sides everything stays green, and the code ignores the handshake. The old `sasCode` assertion covered this and was removed without a replacement.

Non-blocking: (1) the `test-support` guard misses `[workspace.dependencies]` and a `default` feature; (2) `session_guard.rs:107-109, 415` delivers `sasNonce` on a token session and a test pins it, against 4.4 rule 6; (3) the Windows keepalive test claims a normal end that it makes itself; (4) the harness does not count a delivered `sasNonce`; (5) duplicate hex writer and conversions.

Judgements: order and one-time use are right; no `test-support` in the normal dependency tree; a failing generator gives nothing; the unwiped `SasValue` is acceptable (rule 7 covers private keys, and the nonce goes to the peer); family and direction complete; 45 decided cases are right, no assertion weakened; nothing large is needless. 775 passed; 14 of 17 planted defects caught, the three missed are the blocking one and the two manifest edits.

Directions of the orchestrator: fix the blocking one, 1, 3 and 4 now; 2 and 5 go to WP-1.3p. Accepted limitation: `SasValue` is not wiped.

## Engineer round 2 and confirmation (orchestrator by reading the code, 2026-12-28): APPROVE

- `noise_handshake_vectors.rs` starts the exchange from both real sessions in all 6 cases and compares commitment and both codes with the vector's `handshakeHashHex`; the guard reads the root manifest and pins the line `test-support = []`; the Windows test claims only the yes; the harness counts the delivered nonce.
- Engineer's report: 6 of 6 new planted defects caught (hash replaced on the initiator, the responder, both; two manifest edits; uncounted send); workspace 776 passed, 0 failed; clippy Linux and msvc, fmt, style gate clean; 1,414 lines of 1,430. The Windows test never ran.

## Security review (wdt-security-reviewer, opus, 2026-12-28): APPROVE

- Formulas, labels, order and lengths match 4.4; all 12 codes and 12 checks recomputed in Python. 300 pairs of real handshakes with an attacker between them, through the public API: relayed, reflected and swapped values give no code or are refused. Role and hash come from the finished handshake. Generator of the system, failure typed; `test-support` is not in the normal tree. `SasValue` needs no wiping. The messages do no new harm before WP-1.3p. Nothing of the old derivation is left. 482 tests passed. Windows only read, not run.
- Non-blocking: `noise_session.rs:15` `handshake_hash()` is public but only tests call it: limit it (WP-1.3p). `sha2` and `hmac` are built without `zeroize`, older than this WP.

Demands for WP-1.3p:
- One exchange for each session, taken atomically; a failed start uses it up and closes the session. No start when closed, unbound, after a decision or `pairingResult`, or on `presence`, `transferData` or token sessions.
- `sasNonce` counts only after the own `sasCommitment` is queued, `sasReveal` only after the own `sasNonce`. The first value stays; everything else is `unexpectedMessage` and is not delivered.
- QR pairing on both sides: the guard knows the token only on the responder (`session_guard.rs:86`), so an initiator that sent a token would get `sasCommitment` delivered. Test both roles, besides inverting the test at `session_guard.rs:415`.
- The end of the session drops the exchange. The code is shown only after `sasReveal` is queued (WP-1.3q).
