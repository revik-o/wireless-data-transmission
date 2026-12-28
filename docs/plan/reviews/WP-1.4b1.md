# WP-1.4b1 reviews

## Engineer report summary, round 1 (wdt-android-engineer, 2026-12-28): stopped at the size stop, not finished

- 1,436 new lines (830 production and Gradle, 606 tests) against the stop of 1,400. Scope 1 to 6 are written and tested; scope 7 (detekt rule) is not started. The halfway stop was missed: at about 1,215 lines the engineer projected under 1,400 and went on.
- `:core:crypto:test` 19 run, 0 failed; ktlint and animalsniffer of the module pass. Not run: protocol and conformance tests, lint, repository-wide detekt and ktlint, `checkLicenses`, release builds. No defects planted yet.
- Failing: detekt (`NoiseHandshake.kt` AbstractClassCanBeConcreteClass; `HandshakeFixtures.kt` StringShouldBeRawString; `NoiseVectorTest.kt` LargeClass and LongMethod) and 5 style gate findings (two test names with "it" at `HandshakeRulesTest.kt:54` and `:84`, three `_` lambda parameters in `KeyHandlingTest.kt:44` and `:59`).
- Vectors: official 2, handshakes 6, hostile 88 with failing step and token, limits 29 of 74, HKDF 3, SAS 8. The other 45 limit cases (23 preamble, 19 deadline, 3 deviceHello version) are session-layer, as in Rust; the test pins their counts.
- Differences from Rust: a call out of turn gives `HANDSHAKE_OUT_OF_ORDER`; `HandshakeMessage.lengthBytes` is public for the frame reader; the short fingerprint form is an extension in `core/crypto`.
- No public hook for an ephemeral key: only the internal `NoiseXxHandshake.Builder` takes a key source, the fixed-key factory is in test sources.
- BouncyCastle copies that cannot be reached: data of `X25519PrivateKeyParameters`, HMac pads and SHA-256 state, ChaCha20-Poly1305 state, X25519 temporaries, `HKDFParameters` clones.
- The engineer ran `git add --intent-to-add` on the 25 new main files against the brief. No content is staged; left as it is, the commit takes explicit paths.

## Directions of the orchestrator for the finishing round (2026-12-28)

- Cap raised to 1,600 lines for this WP; scope 7 moves to WP-1.4b2.
- A closed `StaticKeyPair` must fail a handshake with a typed failure, not with an untyped `IllegalStateException`.
- Fix the detekt and style gate findings; split `NoiseVectorTest` by vector set instead of suppressing a rule.
- Plant the defects of the brief; run every acceptance command.
- For WP-1.4c: the 45 session-layer limit cases, and `handshakePayloadInvalid` for a message 3 payload that does not parse. For the key storage WP: an export of the private key.
