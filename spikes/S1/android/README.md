# Spike S1, Kotlin half: Noise XX on the JVM and Android 4.4

Own Gradle project, not part of `android/`. Gradle 9.8.1 wrapper, Kotlin 2.5.0, AGP 9.5.3, `org.bouncycastle:bcprov-jdk15to18:1.87` (lightweight API only). The Gradle daemon runs on JDK 21 and code compiles for JDK 17, like `android/`. Set `sdk.dir` in `local.properties` (ignored by git).

## Modules

| Module | Content |
|---|---|
| `noise` | Own Noise XX: `HandshakeState`, `SymmetricState`, `CipherState`, and the spike contract (framing, initiator, responder). Pure Kotlin JVM. The public `HandshakeState.Builder.secureRandom` setter is the injection point that tests use for fixed ephemeral keys; a production module must make it internal or test-only. |
| `verification` | Test support: vectors (`src/main/resources/vectors`), vector suites, class loader report, throughput code, scripted random source for fixed ephemeral keys, JVM tests |
| `peer-cli` | `s1-kotlin-peer respond --listen <address:port>` and `s1-kotlin-peer initiate --connect <address:port>`, same output as `s1-peer` |
| `app` | Android test application (no UI, minSdk 19, targetSdk 37, legacy multidex) with `noise` inside, and instrumented tests that bring `verification` in the test APK only |

## Vector sources

- `noise-xx-cacophony.properties`: https://github.com/mcginty/snow/blob/main/tests/vectors/cacophony.txt (cacophony vectors, Unlicense)
- `noise-xx-noise-c.properties`: https://github.com/rweather/noise-c/blob/master/tests/vector/noise-c-basic.txt (noise-c, MIT)
- `blake3.properties`: https://github.com/BLAKE3-team/BLAKE3/blob/master/test_vectors/test_vectors.json (CC0-1.0 OR Apache-2.0)
- RFC 7748 section 5.2 (X25519), RFC 8439 section 2.8.2 (ChaCha20-Poly1305), FIPS 180 (SHA-256 `abc`) and RFC 4231 case 1 (HMAC) are written into `PrimitiveVectorSuite`.

Only the `Noise_XX_25519_ChaChaPoly_SHA256` entry of each Noise file is kept, converted from JSON to `.properties` so that the JVM and Android read it without a JSON library.

## Commands

All commands run in `spikes/S1/android/`.

JVM tests (vectors, primitives, BLAKE3, handshake behavior, low-order keys, Kotlin to Kotlin contract):

    ./gradlew :verification:test

Cross-language on the JVM, needs `../desktop/target/release/s1-peer` (built by the Rust half, never by this project):

    ./gradlew :verification:crossLanguageTest

JVM numbers and class loader report:

    ./gradlew :verification:installDist && verification/build/install/s1-verification/bin/s1-verification

Command line peers:

    ./gradlew :peer-cli:installDist
    peer-cli/build/install/s1-kotlin-peer/bin/s1-kotlin-peer respond --listen 127.0.0.1:0
    peer-cli/build/install/s1-kotlin-peer/bin/s1-kotlin-peer initiate --connect 127.0.0.1:<port>

Emulators (one at a time, `ANDROID_SERIAL` names the running emulator; AVDs `WDT_API_19` and `Medium_Phone_API_37.0`):

    $ANDROID_HOME/emulator/emulator -avd WDT_API_19 -no-window -no-audio -no-boot-anim -no-snapshot -gpu swiftshader_indirect
    ANDROID_SERIAL=emulator-5554 ./scripts/run-device-tests.sh
    ANDROID_SERIAL=emulator-5554 ./scripts/run-emulator-cross-language.sh

`run-device-tests.sh [package suffix] [extra am arguments]` installs both APKs and calls `adb shell am instrument`, because the test report lines are returned on the instrumentation stream. Logcat on API 19 is a small ring buffer that the Dalvik GC messages overwrite during the throughput test, so logcat alone loses the lines. The Gradle task `:app:connectedDebugAndroidTest` works too (`-Pandroid.testInstrumentationRunnerArguments.package=com.revik.wdt.spike.s1.device`).

`run-emulator-cross-language.sh` starts `s1-peer respond` on the host, runs the Kotlin initiator from the emulator against `10.0.2.2:<port>` and compares the `handshake-hash` lines of both sides.

Stop the emulator with `adb -s emulator-5554 emu kill` and Gradle with `./gradlew --stop`.

## Spike S1 contract

Protocol `Noise_XX_25519_ChaChaPoly_SHA256`, prologue `WDT-spike-S1`, empty handshake payloads, two byte big-endian length prefix on every Noise message. After the handshake: `ping`/`pong`, 1000 messages of 60000 random bytes (from `kotlin.random.Random`, not a cryptographic generator), `done`, then the responder returns the SHA-256 of the 1000 bulk payloads only (not `ping` and `done`). Both peers print `handshake-hash <hex>` and `ok`.

## Rules the code follows

- Any `NoiseException` ends the handshake or transport object: later calls throw `IllegalStateException`, nothing is rolled back and no further read is attempted.
- The scripted random source that supplies fixed ephemeral keys (`ScriptedSecureRandom`) exists only in the `verification` module, which is not part of the app APK or `peer-cli`. The `Builder.secureRandom` setter it plugs into is public in this spike.
- Every socket has a read timeout (30 s) and a connect timeout (10 s).
