# WP-1.4b3: Crypto rules in detekt, crypto tests on the API 19 emulator

- Owner agent: wdt-android-engineer
- Lane: A
- Path scope: `android/`
- Tags: `security`
- Depends on: WP-1.4b2
- Size: at most 700 changed lines

## Goal

The build refuses the calls that D-06 rule 10 forbids and the use of internal test hooks in `src/main`, and the crypto code is proven on Android 4.4, not only on the JVM.

## Scope

1. detekt `ForbiddenMethodCall` for `core/*` and `platform`: `SecureRandom.getInstance`, `setSeed`, `SecureRandom(byte[])`, `Security.addProvider`, `Security.insertProviderAt`; no subclass of `SecureRandom`; no suppression of invisible-member errors. Every planted call fails `detektMain` (TestKit test in `build-logic`, as `DetektTypeResolutionTest`).
2. In `src/main`, only their present callers may use: `HandshakeResult.startSasExchangeWith`, `HandshakeResult.builder`, the constructors of `SasResponder` and `SasInitiator`, `SasCode.derive`, `SasCode.deriveBytes`, `SasAwaitingReveal.builder`, `SasCommitmentDigest.of`, the setters `ephemeralKeyPairSource` and `diffieHellman`, the `allowed...Lengths` parameters of `NoiseXxHandshake`, `X25519KeyPair.generate(randomSource)`, the parameters `cipherFactory` of `SendingCipher` and `ReceivingCipher`, `deriveKeys` of `NoiseSymmetricState` and the start counter of `TransportCipherState`. `TransportKeys.usingSendKey` and `usingReceiveKey` are used only by tests: remove them if the tests can do without. If detekt cannot express "only this caller", propose the simplest way that can.
3. `shortDisplayForm` moves beside `DeviceFingerprint` in `core/protocol`.
4. The crypto tests and vectors run on the emulators with API 19 (legacy) and API 37 (modern), in the instrumented tests that exist, without a second copy of the test logic. Report the time on API 19 for one handshake and for encrypting and decrypting 16 MiB in records of full size.
5. From the security review of WP-1.4b2: `TransportCipherState` marks itself disabled before the operation and usable again only after the counter went up, so that an Error in the failure path cannot leave it usable; a test with an operation that throws an Error while `disable` cannot run, or a named survivor. `X25519KeyPair`: the private key is wiped if deriving the public key throws, and a throwing `SecureRandom()` in the default argument is the typed failure too.
6. Measure on API 19: decrypting 10,000 records of 1 byte of plaintext (time and allocated bytes, as far as API 19 can tell), for the threat model.

## Acceptance

The commands of WP-1.4b2, both `connected...AndroidTest` tasks with their results, `./gradlew test` for the build logic, planted calls with their outcome.
