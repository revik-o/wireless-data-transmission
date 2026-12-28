# WP-1.4b1: Kotlin `core/crypto`, part 1: keys, Noise XX handshake, fingerprint, SAS

- Owner agent: wdt-android-engineer
- Lane: A (android)
- Path scope: `android/core/crypto/`; `android/config/detekt/detekt.yml` for the rule of scope 7; `android/core/conformance/src/main/` only if a vector set has no reader yet
- Tags: protocol, security
- Depends on: WP-1.4a4, WP-1.2r. Blocks WP-1.4b2 and WP-1.4c.
- Size: estimate 900 to 1,100 lines with tests, hard stop at 1,400. Measure after the production code and halfway through the tests; stop with a report when the cap is near.

## Goal

`core/crypto` can run the whole `Noise_XX_25519_ChaChaPoly_SHA256` handshake in both roles, with every hardening rule of D-06, and gives the caller the result that WP-1.4b2 and WP-1.4c build on.

## Read first

D-06 with its hardening rules 1 to 10 and D-42 in `docs/architecture/DECISIONS.md`; PROTOCOL.md sections 2, 4.1, 4.2, 4.4 and section 11 items 1, 2 and 13; the crypto rows of `docs/architecture/CROSS_LANGUAGE_NETWORKING.md`. The Rust counterpart is `desktop/crates/wdt-crypto/src/`: the same behaviour and the same failure kinds, in Kotlin's own shape. `spikes/S1/android/noise/` shows that the primitives work on API 19; it is spike code that lacks the hardening rules, so do not copy it over.

## Scope

1. Static key pair: generated with `SecureRandom()` only, a holder that keeps the private key in one `ByteArray`, wipes it on `close()` and shows at most the fingerprint in `toString`. Built from stored bytes too (storage itself is a later WP).
2. Fingerprint: SHA-256 of the static public key, with the wire form and the short UI form of PROTOCOL.md section 2. Reuse a type of `core/protocol` if there is one, and do not add a second.
3. Diffie-Hellman with the checks of rule 1 inside it: canonical encoding before `generateSecret` (`nonCanonicalKey`), BouncyCastle's exception for an all-zero result mapped to `lowOrderKey`, and an own constant-time check of the output. Failure in the operation that first uses the hostile key, nowhere else.
4. Handshake for both roles, with the prologue: exact sizes (message 1 is 32 bytes, message 2 is 96, message 3 is 65 to 320) checked before anything is decrypted and the payload limit checked before anything is encrypted; the remote static key is available after message 2 (initiator) and message 3 (responder), so that the caller can check trust at the fixed points of rule 4. After any failure the state is wiped and every further call is refused; no rollback. The API makes a wrong order of steps impossible or refuses it.
5. Result: both transport keys in a wiping holder, the handshake hash and the remote static key as copies. `split()` once only, with the handshake state wiped after it.
6. SAS by PROTOCOL.md 4.4: RFC 5869 HKDF through `HKDFBytesGenerator`, the RFC 5869 SHA-256 cases first, then the SAS vectors.
7. detekt `ForbiddenMethodCall` for `core/*` and `platform`: `SecureRandom.getInstance("SHA1PRNG")` or a rule that covers it, `setSeed`, `SecureRandom(byte[])`, `Security.addProvider`, `Security.insertProviderAt`. Show for each that a planted call fails `detektMain`.

Only BouncyCastle's lightweight API (`org.bouncycastle.crypto.*`), never the provider. Failures are typed, and no error value, log or `toString` holds a key, the handshake hash or the SAS. An injected ephemeral key exists only in test source sets; say how the production code stays free of a public hook.

Not in scope: transport records, nonces after the handshake and in-place decryption (WP-1.4b2), sockets, deadlines and trust decisions (WP-1.4c), key storage, the run on the API 19 emulator (WP-1.4b2).

## Tests

- Vectors: `noise/official-noise-vectors.json`, `handshakes.json` (the handshake messages and the fingerprints), `hostile-public-keys.json` (every outcome, failure kind and failing step, the accepted control case included), `handshake-limits.json`, and `sas/`. Every case runs; a test counts them, so that a case nobody handles fails.
- Tampering with messages 2 and 3 (flipped tag, cut, swapped) and with the prologue: the failure, and that the state is unusable afterwards.
- The wipes: private key, ephemeral key, chaining key and transport keys are zero after `close()`, after a failure and after `split()`. Copies inside BouncyCastle that we cannot reach are listed in the report.
- Plant one defect for each rule of scope 3 to 5 in a scratch copy outside the repository and outside `/tmp`; report caught of planted and name survivors. If you cannot delete the copy, leave it and name it.

## Acceptance

`cd android && ./gradlew :core:crypto:test :core:protocol:test :core:conformance:test lint detektMain detektTest ktlintCheck animalsnifferMain checkLicenses`; `assembleLegacyRelease assembleModernRelease` still build; style gate on `android`. API 19 rules: no `java.util.Base64`, no Java 8 API that `animalsniffer` refuses. No git writes, `git add --intent-to-add` included. Report under 30 lines: scope items with their tests, vector counts, planted defects, size, results, CHANGED PATHS, open questions, and anything where Rust and the text differ.
