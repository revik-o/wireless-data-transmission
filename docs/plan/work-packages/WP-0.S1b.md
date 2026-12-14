# WP-0.S1b: Spike S1, Kotlin Noise XX on the JVM and Android 4.4

- Owner agent: wdt-android-engineer
- Lane: A android
- Path scope: `spikes/S1/android/` (its own Gradle project, not included in `android/settings.gradle.kts`)
- Tags: security
- Depends on: WP-0.3 and WP-0.3b, committed; the Rust peer of WP-0.S1a for the cross-language run (built in parallel; use it once `spikes/S1/desktop/target/release/s1-peer` exists)
- Size estimate: M

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. The engineer does not commit. The orchestrator commits after the reviews.

## Goal

Answer whether WDT can run Noise XX in Kotlin on the JVM and on Android 4.4: which implementation (an existing JVM library, or a minimal Kotlin Noise XX on BouncyCastle primitives), proof against the official vectors, a cross-language handshake with the Rust `snow` peer, and crypto throughput on the JVM, the API 19 emulator and the API 37 emulator.

## Scope

- Evaluate existing JVM Noise libraries (for example `com.southernstorm:noise-java`): license, maintenance, API 19 compatibility, whether it supports `Noise_XX_25519_ChaChaPoly_SHA256` with BouncyCastle or its own primitives. No GPL code, and do not copy code from any project; clean-room.
- If no library fits, write a minimal Kotlin Noise XX (`HandshakeState`, `SymmetricState`, `CipherState` per the Noise specification revision 34) on `org.bouncycastle:bcprov-jdk15to18:1.87` lightweight API (X25519, ChaCha20-Poly1305, SHA-256, HKDF per Noise), as D-42 decided.
- Tests on the JVM: the official vectors for `Noise_XX_25519_ChaChaPoly_SHA256` (same source as WP-0.S1a; record URL and license), and a Kotlin-to-Kotlin run of the contract.
- Cross-language: Kotlin initiator against `s1-peer respond`, and `s1-peer initiate` against a Kotlin responder, on the JVM; and from the API 19 emulator (Kotlin initiator to the host `s1-peer respond` at `10.0.2.2`), with matching `handshake-hash` lines.
- An Android test app in `spikes/S1/android/` (minSdk 19, legacy-style Views or no UI, instrumented tests) that runs on the API 19 emulator `WDT_API_19` and the API 37 emulator `Medium_Phone_API_37.0`:
  - the vectors;
  - D-42 check: BouncyCastle classes load from the app, not from the platform's internal copy (show the class loader or the code source);
  - throughput: ChaCha20-Poly1305 encrypt plus decrypt of 60000-byte messages and BLAKE3 (`Blake3Digest`) over 16 MiB (MiB/s), handshake time (median of 20). Also on the JVM.
- A `README.md` in `spikes/S1/android/` with the exact commands.

## Spike S1 wire contract (identical in WP-0.S1a and WP-0.S1b)

- Protocol name `Noise_XX_25519_ChaChaPoly_SHA256`, prologue the ASCII bytes `WDT-spike-S1`, empty handshake payloads.
- Over TCP, every Noise message (handshake and transport) is framed with a 2-byte big-endian length prefix, so each message is at most 65535 bytes.
- Each run generates fresh static key pairs on both sides.
- Script after the handshake:
  1. The initiator sends the transport message `ping`; the responder answers `pong`.
  2. The initiator sends 1000 transport messages of 60000 random bytes each, followed by the message `done`.
  3. The responder answers with the SHA-256 of everything it received, as 32 raw bytes in one transport message.
  4. The initiator compares that with its own SHA-256 and exits non-zero on mismatch.
- Both sides print one line `handshake-hash <64 lowercase hex>` to standard output, then `ok` on success. A test compares the two hashes.
- Command line of the Rust peer `s1-peer` (WP-0.S1a): `s1-peer respond --listen <address:port>` and `s1-peer initiate --connect <address:port>`. A responder serves one connection and then exits.
- From an Android emulator, the host is `10.0.2.2`. Use `adb reverse tcp:<port> tcp:<port>` or `adb forward` when the emulator listens.

## Out of scope

- Production modules (`android/core/crypto`, `desktop/crates/*`): the spike informs WP-1.x and is not promoted here.
- `docs/` (propose text in the report; the orchestrator commits `docs/research/spike-S1-noise.md` from both reports).
- Code from GPL projects; clean-room only.

## Inputs to read

- `docs/architecture/DECISIONS.md` D-42, D-44, D-51, D-56 and the Noise decisions; `docs/protocol/PROTOCOL.md` handshake section; `docs/architecture/CROSS_LANGUAGE_NETWORKING.md`; `docs/architecture/ANDROID_PLATFORM_MATRIX.md`
- `docs/research/VERSION_BASELINE.md` (use the same Kotlin, AGP and Gradle versions as `android/`)
- `spikes/README.md`; `docs/knowledge/LESSONS_LEARNED.md`

## Acceptance criteria

1. Vectors pass on the JVM, on API 19 and on API 37.
2. Cross-language handshake and the full contract work in both directions on the JVM and from the API 19 emulator, with matching handshake hashes.
3. BouncyCastle loads from the app on API 19 (D-42), or the report says what failed and tries `bcprov-jdk18on`.
4. A numbers table: JVM, API 19 emulator, API 37 emulator (emulator numbers are indicative only; say so).
5. A recommendation: library or own implementation, with reasons.

## Required tests

- JVM unit tests (vectors, contract), instrumented tests on both emulators (one emulator at a time, with `ANDROID_SERIAL`). Reliability: none.

## Commands to run

- the spike's own Gradle commands (document them in the README)
- the cross-language runs with `spikes/S1/desktop/target/release/s1-peer`

## Notes from the orchestrator

- The Rust peer is being built in parallel by WP-0.S1a. Start with the evaluation, the vectors and the Kotlin-to-Kotlin run; do the cross-language part when the binary exists. If it does not exist when everything else is done, report and stop; do not build it yourself (lane B).
- Name every lambda parameter, even in spike code; no comments.
- Stop Gradle daemons and emulators you start.
- Report: SUMMARY, CHANGED PATHS, COMMANDS RUN with results, NUMBERS (table), NEW DEPENDENCIES, PROPOSED TEXT for `docs/research/spike-S1-noise.md` (Kotlin part and recommendation), OPEN QUESTIONS.

---

## Outcome (filled by the orchestrator after the commit)

- Commit SHA:
- CI run:
- Review rounds:
- Follow-ups created:
