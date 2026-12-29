# WP-1.4b2 reviews

## Engineer report summary (wdt-android-engineer, 2026-12-29)

- Stopped once at 990 lines (limit 800); the orchestrator raised the cap to 1,150. End: 1,117 changed lines, 319 of them new in `src/main`.
- `TransportKeys.takeCiphers()` once; `encryptFrame` returns the wire frame, n + 18 bytes, in one array; decryption in place through one retained 8 KiB array, because BouncyCastle 1.87 copies its input when it overlaps the output (measured: under 8,192 bytes allocated for a full frame).
- Tests: crypto 74, protocol 134, conformance 40. Vectors: 13 nonce cases, 6 official transport messages, 24 records after the handshakes.
- Planted 53, caught 49. Survivors: two wipes that cannot be observed, `split()` without `wipedOnFailure` (nothing in between can be made to throw), `InitiatorHandshake` back to two separate calls (no deterministic test).
- Departure from the brief: `InitiatorHandshake` has no lock of its own any more; the key is taken inside the locked read step. Accepted by the orchestrator, for the reviewers to check.
- For WP-1.4b3: the internal constructor parameters `SendingCipher.cipherFactory`, `ReceivingCipher.cipherFactory`, `NoiseSymmetricState.deriveKeys` and the start counter of `TransportCipherState`.
- For WP-1.4c: whoever takes the ciphers closes them.

## Code review round 1 (wdt-code-reviewer, opus, 2026-12-29): REQUEST_CHANGES

Blocking:
1. `TransportKeys.kt:16-20`: the keys are given up before the ciphers exist; when the 8 KiB of `ReceivingCipher` cannot be allocated, both keys stay unwiped (proved with a full heap).
2. `TransportRecordTest.kt`: disabled cipher and wiped key are checked only for the flipped bit, not for wrong length, replay and reordering; a mutant survived. The code is right.

Non-blocking: overflow case of the range test; `toList()` before the wipe; `const val FORBIDDEN_COUNTER`; the counter by reflection guards nothing a caller can notice.

Judgements: 6,000 random records agree with the ChaCha20-Poly1305 of the JDK, 3,004 forged ones refused with a zero range; 3,000 close races and 4,000 of `InitiatorHandshake` right; the 4 survivors of the engineer are acceptable; the departure in `InitiatorHandshake` is accepted.

For WP-1.4c: close `TransportCiphers`; `encryptFrame` takes a whole array, which fits `RecordCodec.encode`; `RecordCodec.decode` needs an overload with a range, otherwise the reader makes one more full copy than D-89 counts.
For WP-1.4b3: `X25519KeyPair.generate(randomSource)` joins the list; `usingSendKey` and `usingReceiveKey` are used only by tests.

Directions: fix everything in one pass; drop the reflection check.

## Fix round 1 (2026-12-29), confirmed by the orchestrator in the code

- All six findings fixed: `takeCiphers()` builds the ciphers before it gives up the secrets; every refused frame is checked for a wiped key and a disabled cipher. 1,120 changed lines; crypto tests 74.
- 56 planted, 50 caught. Survivors: the order in `takeCiphers()` (nothing injectable can fail there), a counter raised early (not noticeable for a caller), two wipes that cannot be observed, `split()` without `wipedOnFailure`, `InitiatorHandshake` in two calls.

## Security review (wdt-security-reviewer, opus, 2026-12-29): APPROVE

- Non-blocking, both to WP-1.4b3: (1) `TransportCipherState.kt:20-33`: "disabled" is set by a call after the failure, and a real `StackOverflowError` can hit that call too (sending: 60 of 126 left the cipher usable, 96 left the key unwiped until `close()`; no ciphertext returned, no nonce repeated on the wire, no way for a peer). Set `isDisabled = true` before the operation and back after the counter. (2) `X25519KeyPair.kt:14-22`: the private key stays unwiped if deriving the public key throws; a throwing `SecureRandom()` in the default argument is untyped.
- Ran: races of `takeCiphers()` (80,000 rounds), injected Errors at every step, 2,000 forged full frames, HEAD against the new classes over 200 good and 2,631 tampered handshakes: identical results.
- Unverified plaintext can be seen by another thread in the caller's array while decryption runs (1,882 of 2,000 runs).

Demands for WP-1.4c:
- a. The reader alone owns the frame array until `decryptInPlace` returns, uses only the returned length, and reads nothing from it after an exception.
- b. `TransportCiphers` is closed in a `finally` on every path, Errors included.
- c. Any Throwable of a cipher aborts the session, no second try; the frame length is checked before the call, because a range outside the array does not disable the cipher.
- d. `takeCiphers()` only after the trust check (it allocates 8 KiB; D-89 counts 8 KiB for each pending handshake).
- e. Drop the `ReceivingCipher` at the close request: its 8 KiB beside the discard buffer would be 64 KiB for 8 closing strangers, against a margin of 0.08 MiB.
- Threat model: section 5 does not limit the rate of tiny records, about 70 bytes of garbage for each byte sent in Kotlin, one reader thread for each session; a line for section 10 after the measurement on API 19 (WP-1.4b3).
