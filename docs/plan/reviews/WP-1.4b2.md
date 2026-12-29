# WP-1.4b2 reviews

## Engineer report summary (wdt-android-engineer, 2026-12-29)

- Stopped once at 990 lines (limit 800); the orchestrator raised the cap to 1,150. End: 1,117 changed lines, 319 of them new in `src/main`.
- `TransportKeys.takeCiphers()` once; `encryptFrame` returns the wire frame, n + 18 bytes, in one array; decryption in place through one retained 8 KiB array, because BouncyCastle 1.87 copies its input when it overlaps the output (measured: under 8,192 bytes allocated for a full frame).
- Tests: crypto 74, protocol 134, conformance 40. Vectors: 13 nonce cases, 6 official transport messages, 24 records after the handshakes.
- Planted 53, caught 49. Survivors: two wipes that cannot be observed, `split()` without `wipedOnFailure` (nothing in between can be made to throw), `InitiatorHandshake` back to two separate calls (no deterministic test).
- Departure from the brief: `InitiatorHandshake` has no lock of its own any more; the key is taken inside the locked read step. Accepted by the orchestrator, for the reviewers to check.
- For WP-1.4b3: the internal constructor parameters `SendingCipher.cipherFactory`, `ReceivingCipher.cipherFactory`, `NoiseSymmetricState.deriveKeys` and the start counter of `TransportCipherState`.
- For WP-1.4c: whoever takes the ciphers closes them.
