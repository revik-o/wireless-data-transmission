# Reviews: WP-0.S1b Spike S1, Kotlin Noise XX on the JVM and Android 4.4

## Engineer report (summary)

- Own minimal Kotlin Noise XX (about 400 lines, revision 34) on `bcprov-jdk15to18` 1.87 lightweight API in `spikes/S1/android/noise`; no Noise library (noise-java evaluated from its published design only: own primitives, unmaintained, would add a second crypto stack next to D-42).
- Proof: cacophony and noise-c XX vectors plus X25519, ChaCha20-Poly1305, SHA-256, HMAC and BLAKE3 vectors pass on the JVM, API 19 and API 37; HKDF counter mutation fails the vector tests; contract known-answer hash `57d44ff0…4ce3` equals the Rust value; cross-language handshake both directions on the JVM, and from the API 19 and API 37 emulators to the host Rust responder (API 37 only with `ACCESS_LOCAL_NETWORK` granted; without it a 10 s connect timeout).
- D-42 confirmed: BouncyCastle classes load from the app's `PathClassLoader` on API 19; the boot loader has no `SHA256Digest`.
- Low-order keys: BouncyCastle rejects all-zero results; `LowOrderPublicKeyTest` covers five points; any `NoiseException` ends the object, no rollback. Fixed-ephemeral keys only through a scripted `SecureRandom` in test code.
- Numbers (median; emulators indicative only): ChaCha20-Poly1305 encrypt plus decrypt JVM 135, API 19 2.8, API 37 8.6 MiB/s; BLAKE3 JVM 515, API 19 11, API 37 29 MiB/s; handshake (setup excluded) JVM 1.2, API 19 about 9.5, API 37 5.7 ms. Full contract from API 19 to host 13.6 s.
- Open: multidex needed for the legacy debug APK (BouncyCastle 7.65 MB `classes2.dex`); test-support module for vectors in WP-1.x; emulator run-to-run variation up to 60 %.

## wdt-code-reviewer, round 1

Pending.

## wdt-security-reviewer, round 1

Pending.
