# Spike S1: Noise on the JVM and Android 4.4

Work packages WP-0.S1a (Rust, `spikes/S1/desktop/`) and WP-0.S1b (Kotlin, `spikes/S1/android/`), December 2026. Reviews: `docs/plan/reviews/WP-0.S1a.md` and `docs/plan/reviews/WP-0.S1b.md`. The security findings went into D-06, D-08 and PROTOCOL.md 4.2 to 4.7 (FU-16).

## Question

Can WDT run `Noise_XX_25519_ChaChaPoly_SHA256` in Kotlin on the JVM and on Android 4.4 (API 19)? Which implementation should it use? Does the Kotlin side interoperate with Rust `snow`? How fast are the cryptographic primitives on each target?

## Answer

Yes. WDT uses its own minimal Kotlin Noise XX on the BouncyCastle `bcprov-jdk15to18` 1.87 lightweight API in `core/crypto`, as D-06 and D-42 prescribe. It passes the official vectors on the JVM, API 19 and API 37, and it interoperates with `snow` 0.10.3 in both roles. On API 19, encryption and hashing are far slower than the Wi-Fi line rate, so the Android engine must encrypt and hash in parallel with network IO, and checkpoint H1 must measure a real Android 4.4 phone (risk R1).

## Shared contract

- Prologue `WDT-spike-S1`, empty handshake payloads.
- A 2-byte big-endian length prefix on every message.
- After the handshake, `ping` and `pong`, then 1000 bulk messages of 60000 bytes and `done`.
- The responder replies with the SHA-256 of the bulk payloads only.
- Both peers print `handshake-hash <hex>`, then `ok`.

The Kotlin bulk data comes from `kotlin.random.Random`, which is not a cryptographic generator and is enough for this contract.

The known-answer handshake uses the cacophony keys:
- initiator static `e61ef991…14d1` and ephemeral `893e28b9…464a`;
- responder static `4a3acbfd…4893` and ephemeral `bbdb4cdb…375b`.

It gives the hash `57d44ff0cc9b2f5d043acabe138422033bb63a6ff4900656a2590734ba9b4ce3` in Rust, in Kotlin and in an independent Python implementation.

## Conformance

- **Noise vectors:** the `Noise_XX_25519_ChaChaPoly_SHA256` entries from cacophony (Unlicense) and noise-c (MIT) pass in both languages. Every handshake and transport ciphertext and the handshake hash match. The vendored files are identical to upstream. The two files share one key set.
- **Primitive vectors in Kotlin:** X25519 (RFC 7748), ChaCha20-Poly1305 (RFC 8439), SHA-256, HMAC-SHA-256 (RFC 4231) and BLAKE3 (8 official input lengths) pass on the JVM, API 19 and API 37.
- **Mutations caught:** in Rust, the prologue, the protocol name, the payload check, the bulk count and the output format. In Kotlin, 12 of 12: prologue, token order, both HKDF outputs, MixKey, DecryptAndHash, name padding, nonce byte order, offset and increment, and Split direction.
- **Cross-language:** the handshake hashes match for Kotlin to Rust and Rust to Kotlin on the JVM, and for the Kotlin initiator on the API 19 and API 37 emulators against the host Rust responder.

## D-42 on Android 4.4

The `org.bouncycastle.crypto.*` classes of `bcprov-jdk15to18` 1.87 load from the app's own `PathClassLoader` on API 19, and the boot class path has no `SHA256Digest`. `bcprov-jdk18on` was not needed. On API 19, `SecureRandom()` resolves to AndroidOpenSSL. The 2013 PRNG fix covers API 16 to 18 only, so nothing extra is needed.

## Performance

Host: AMD Ryzen 7 7735U. Emulators run under KVM, and their numbers are indicative only. Handshake times exclude static key generation and state building.

| Measure | Rust (release) | Kotlin JVM | Kotlin API 19 emulator | Kotlin API 37 emulator |
|---|---|---|---|---|
| ChaCha20-Poly1305 encrypt plus decrypt, 60000-byte messages | 842 MiB/s | 133 to 158 MiB/s (host load) | 2.8 MiB/s | about 19 MiB/s (still warming) |
| ChaCha20-Poly1305 encrypt alone | 1632 MiB/s | 259 MiB/s | 5.7 MiB/s | up to 38 MiB/s |
| BLAKE3, single thread | 4556 MiB/s (64 MiB) | 505 MiB/s (16 MiB) | 11 MiB/s | up to 55 MiB/s |
| XX handshake, both sides in one process | 0.30 ms | 0.54 ms | 8.4 ms | 2.8 ms |
| Static key generation (Rust: both sides plus state building) | 0.12 ms | 0.03 ms | 0.40 ms | 0.08 ms |
| XX handshake over loopback TCP, initiator's view | 0.33 ms | | | |

Kotlin warm-ups: 200 handshakes on the JVM and 20 on the emulators. Medians come from 5 runs on the JVM and 9 in Rust; the emulator figures are the ranges of 3 runs. Emulator numbers varied by up to 60 % between runs.

Reading:
- The desktop is never limited by cryptography.
- On the API 19 emulator, Dalvik ChaCha20-Poly1305 encrypts at about 5.7 MiB/s on one core, which is below typical Wi-Fi rates.
- WP-0.S3 measures transfer throughput. WP-8.1d profiles the Kotlin engine and compares the platform ChaCha20-Poly1305 on API 28 and later with BouncyCastle. H1 measures the Xperia M2.

## Lessons carried into WP-1.x

These are now rules in D-06 and PROTOCOL.md 4.2 to 4.7:
- **Hostile keys:** reject non-canonical and low-order public keys at the same step in both languages. `snow` accepts an all-zero result unless a custom resolver checks for it.
- **Session end:** any Noise failure ends the session, with no rollback.
- **Sizes:** message 1 is exactly 32 bytes, and every handshake message has an exact size range, checked before decrypting.
- **Deadlines:** one deadline for the whole handshake, plus one per frame.
- **Trust checkpoints:** the remote static key is checked before message 3 on the initiator, and trust is checked after message 3 on the responder.
- **Key handling:**
  - Wipe key material after `split()` and on close.
  - Allow `split()` once only.
  - Return copies of the handshake hash and of the remote static key.
  - Keep key holders out of `toString` and out of errors.
  - The fixed-ephemeral and scripted-random hooks exist in test code only. In the spike the Kotlin `Builder.secureRandom` setter is public, and `core/crypto` makes it internal.
- **Kotlin specifics:**
  - mark failure in `finally`;
  - check the 65519-byte plaintext limit before encrypting;
  - use BouncyCastle `HKDFBytesGenerator` for the RFC 5869 HKDF of the SAS;
  - never use `SHA1PRNG`, `setSeed` or `SecureRandom(byte[])`, and never insert the BouncyCastle provider;
  - compare the QR pairing token in constant time.
- **Android 17:** without `ACCESS_LOCAL_NETWORK`, a TCP connect to the LAN times out after 10 s instead of failing at once. The UI needs a hint on timeout when the permission is missing.
- **Multidex:** BouncyCastle puts the legacy debug APK into a second dex file (7.65 MB in `classes2.dex`), which D-55's exit plan has to cover.
- **Test-support module:** the vector suites need a module that the instrumented tests can use but the app APK never contains.
