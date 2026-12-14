# Reviews: WP-0.S1b Spike S1, Kotlin Noise XX on the JVM and Android 4.4

## Engineer report (summary)

- Own minimal Kotlin Noise XX (about 400 lines, revision 34) on `bcprov-jdk15to18` 1.87 lightweight API in `spikes/S1/android/noise`; no Noise library (noise-java evaluated from its published design only: own primitives, unmaintained, would add a second crypto stack next to D-42).
- Proof: cacophony and noise-c XX vectors plus X25519, ChaCha20-Poly1305, SHA-256, HMAC and BLAKE3 vectors pass on the JVM, API 19 and API 37; HKDF counter mutation fails the vector tests; contract known-answer hash `57d44ff0…4ce3` equals the Rust value; cross-language handshake both directions on the JVM, and from the API 19 and API 37 emulators to the host Rust responder (API 37 only with `ACCESS_LOCAL_NETWORK` granted; without it a 10 s connect timeout).
- D-42 confirmed: BouncyCastle classes load from the app's `PathClassLoader` on API 19; the boot loader has no `SHA256Digest`.
- Low-order keys: BouncyCastle rejects all-zero results; `LowOrderPublicKeyTest` covers five points; any `NoiseException` ends the object, no rollback. Fixed-ephemeral keys only through a scripted `SecureRandom` in test code.
- Numbers (median; emulators indicative only): ChaCha20-Poly1305 encrypt plus decrypt JVM 135, API 19 2.8, API 37 8.6 MiB/s; BLAKE3 JVM 515, API 19 11, API 37 29 MiB/s; handshake (setup excluded) JVM 1.2, API 19 about 9.5, API 37 5.7 ms. Full contract from API 19 to host 13.6 s.
- Open: multidex needed for the legacy debug APK (BouncyCastle 7.65 MB `classes2.dex`); test-support module for vectors in WP-1.x; emulator run-to-run variation up to 60 %.

## wdt-code-reviewer, round 1

Verdict: REQUEST_CHANGES

Blocking:

1. Nine unnamed lambda parameters (`repeat`, `map`): `ChaChaPolyThroughput.kt:16,22,25`, `Blake3Throughput.kt:11,22`, `HandshakeTiming.kt:13,14,20`, `ContractInitiator.kt:30`. The brief requires named parameters even in spike code; the style gate excludes `spikes/**`.
2. `ThroughputSettings.kt:11`: 3 handshake warm-ups leave the JVM unoptimised; the reported JVM handshake 1.2 ms is about 2.2 times the real figure (0.55 ms with 200 warm-ups). Raise the JVM warm-up, keep a device override, rerun, correct the table, state the emulator warm-up counts.

Non-blocking: BLAKE3 output never read (fold it into the returned value); `RustPeerTest.kt:70` reads output before the bounded wait; `run-emulator-cross-language.sh:7` trap uses an unset variable under `set -u`, and line 9 binds `0.0.0.0` (use `127.0.0.1`); `app/build.gradle.kts:30-32` `abortOnError = false` disables a check; unused `DIGEST_BYTES` (check the digest length or delete); bulk data from `kotlin.random.Random` (mention in the report); for WP-1.x: one `split()` only, wipe after, return a copy of the remote static key.

Confirmed: Noise revision 34 steps; 12 of 12 mutations killed by the vectors and the known-answer test; vector files identical to upstream; contract and known-answer equal to Rust; benchmark setup outside the timer; wrapper jar and distribution checksums match Gradle 9.8.1; no GPL; test-only code only in `verification` (test APK). 18 JVM and cross-language tests pass with `--rerun-tasks`.

Orchestrator direction: fix both blocking items and all non-blocking spike items; the WP-1.x lessons go to the report text.

## Engineer round 1 fixes (summary)

- All nine lambdas named; grep finds no unnamed lambda.
- Handshake warm-up 200 on the JVM, 20 on devices; JVM handshake 0.54 ms (was 1.21). Rerun on JVM, API 19 and API 37 (one emulator at a time).
- BLAKE3 digest returned and printed (identical on all three targets); `RustPeerTest` waits with a bound before reading; script initialises `peerProcess` and binds `127.0.0.1:0`; `abortOnError = false` removed and `:app:lintDebug` passes; digest length checked with `DIGEST_BYTES`; README mentions `kotlin.random.Random` and the public `Builder.secureRandom` setter.
- Numbers: ChaCha20-Poly1305 combined JVM 132.7, API 19 2.8 to 2.9, API 37 up to 18.8 MiB/s (warming); BLAKE3 JVM 505, API 19 11, API 37 up to 55 MiB/s; handshake JVM 0.54, API 19 8.4, API 37 2.8 ms.
- Checks: 18 JVM and cross-language tests with `--rerun-tasks`; API 19 and API 37 device tests 3 times each; cross-language from both emulators with matching hashes.

## wdt-code-reviewer, round 2

Verdict: APPROVE

- Both blocking items verified: no unnamed lambdas; handshake median 0.54 to 0.57 ms on a fresh copy with 200 warm-ups.
- All six non-blocking items done; `:app:lintDebug` 0 errors, 2 warnings (`DataExtractionRules` for WP-1.x).
- Non-blocking: JVM ChaCha encrypt plus decrypt measured 157 to 158 MiB/s here against the reported 132.7 (host load); the report gives a range.
- Checks: 18 tests with `--rerun-tasks`; lint; three verification runs on a scratch copy; 67 paths in scope; `.idea/` stays out of the commit.

## wdt-security-reviewer, round 1

Verdict: APPROVE (recommendation holds: own Noise XX on BouncyCastle in `core/crypto`, as D-06 prescribes; noise-java fails D-06's "maintained" condition)

Lessons for WP-1.x and `core/crypto` (non-blocking):

- Low-order keys: BouncyCastle's all-zero check catches every small-order input; for a hostile `e` the responder fails inside `writeMessage` of message 2 before sending. The D-06 vector should name the failing step so Rust fails at the same point.
- `HandshakeState.kt:63-70`, `NoiseTransport.kt:14-22`: mark failure in `finally` (or on `Throwable`), not only on `NoiseException`.
- Nonces correct (unsigned counter, -1 reserved, little-endian at offset 4, verified at high counters); keep an injected-counter test and a matching snow vector. Check the plaintext limit (65519) before encrypting, not after.
- Message 1 must be exactly 32 bytes and handshake payloads at most 4,096 bytes before decrypting (probe: a 65535-byte message 1 was accepted).
- No whole-handshake deadline; no write timeout in `java.net` (watchdog from CROSS_LANGUAGE_NETWORKING.md).
- Key material: `destroy()` after `split()` and on close, redacting `toString`, return copies of the handshake hash and remote static key.
- Fixed-ephemeral hook: the public `Builder.secureRandom` setter is the hook; make it `internal` with test fixtures or ban it outside tests (README overstates "no test hooks").
- `SecureRandom()` on API 19 resolves to AndroidOpenSSL; the 2013 PRNG fix covers API 16 to 18 only, so nothing extra is needed. Forbid `SHA1PRNG`, `setSeed` and `SecureRandom(byte[])`; never insert the BouncyCastle provider.
- SAS needs RFC 5869 HKDF: use BouncyCastle `HKDFBytesGenerator` with RFC 5869 vectors.
- QR pairing token: `org.bouncycastle.util.Arrays.constantTimeAreEqual`.
- Smaller: wider class loader report; loopback listen address in the emulator script; MIT notice with noise-c vectors; both Noise vector files share one key set.

Threat model notes (to the architect, FU-16): one private key gives many fingerprints (X25519 ignores bit 255 and reduces u >= p; probe completed a handshake with bit 255 flipped and got a different fingerprint; snow behaves the same): reject non-canonical keys in both implementations with a vector. State "message 1 is exactly 32 bytes" in PROTOCOL.md 4.2. Fix the step and error of low-order rejection.

Checks: all 67 paths read; vector files identical to the Rust half's; BouncyCastle 1.87 sources read; Java probe against the built `noise.jar` (nonce encoding, exhaustion, oversized message 1, non-canonical key), confirmed with Python `cryptography`; engineer's JUnit results (18 JVM, 2 cross-language, 0 failures); wrapper identical to `android/`. No live advisory lookup for BouncyCastle 1.87.
