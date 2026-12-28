# WP-1.4d: Kotlin: the messages and the exchange of the six-digit code, old derivation removed

- Owner agent: wdt-android-engineer
- Lane: A
- Path scope: `android/core/protocol/`, `android/core/crypto/`, `android/core/conformance/`
- Tags: `security`, `protocol`
- Depends on: WP-1.2s (vectors, 4fce3fc), WP-1.4b1 (db76eba). Its Rust counterpart is WP-1.3o; the behaviour is the same, the shape is Kotlin's own.
- Size: at most 900 changed lines (OR-4 rule 5); stop with a report before passing it

## Goal

Kotlin knows the three messages of the code exchange and can run the exchange as a value without a network. No code can be made from the handshake hash alone any more.

## Read first

D-91 points 1 to 3 and D-06 rule 10; PROTOCOL.md 4.4 (formulas, rules 1 to 4, 6 and 7), the three rows in section 6, section 11 item 35; `docs/protocol/vectors/README.md` lines on `sas/` and the three schemas; `docs/plan/reviews/WP-1.2s.md` (the list of what fails today); `docs/plan/reviews/WP-1.4b1.md`, the code review: a race in `close()` was found there; `docs/plan/reviews/WP-1.3o.md` (the reviews of the Rust half). The Rust code is `desktop/crates/wdt-crypto/src/sas_*.rs`.

## Scope

1. `core/protocol`: `sasCommitment`, `sasNonce`, `sasReveal`, each with its one member of 64 lowercase hex characters, as the schemas say; encode and decode. `ProtocolVectorConformanceTest` runs the files that it lists: add the three, 35 types instead of 32, and make a message file that nobody lists fail the test.
2. `core/crypto`, the exchange as types, so that a wrong order does not compile or cannot give a code:
   - Responder: draws its nonce, gives the commitment; takes the initiator's nonce and gives the reveal and the code together. There is no way to get the code or the reveal before the initiator's nonce is there.
   - Initiator: takes the commitment, only then draws its nonce and gives it; takes the reveal and gives the code, or a typed failure for a commitment that does not match. After a mismatch no code can be had.
   - Kotlin cannot consume a value, so each step works once: a second use is a typed failure and gives nothing, also when two threads call it at the same moment or `close()` runs in between.
   - `HandshakeResult` starts the exchange for its role with its own handshake hash, so that nobody can take the wrong role or a foreign hash.
   - Nonces come from `SecureRandom()` with the default constructor. A generator that throws is a typed failure and gives nothing. A test sets the source through an `internal` constructor parameter, not through a setter; name every `internal` hook that stays in `src/main`, because WP-1.4b2 forbids their use there with detekt.
   - Hash, nonces and commitment have exactly 32 bytes, otherwise a typed failure. Every `ByteArray` is copied in and out, so that a caller cannot change a commitment before the check.
   - Nonces are wiped on `close()`, after the last step and after a failure. No nonce, commitment input or code appears in `toString`, an exception or a log. That includes the three message classes of `core/protocol`: a data class would print the value, so redact it and test it.
3. Removed: `SasCode.fromHandshakeHash`, `HandshakeResult.sasCode()`, the label "WDT SAS v1". `SasCode` keeps its digits and both display forms.

Not here (WP-1.4c and WP-1.4e): the place and order of the messages on a session, timers, rates, the pairing place, the pause, the gate of the sender, the scenario harness.

## Tests

- `sas/codes.json` (12 cases: commitment, `sasBytes`, number, code, both forms), a new runner for `sas/commitment-checks.json` (2 valid, 10 refused), `FixedKeyHandshakeVectorTest` runs the exchange from both real results with fixed nonces and compares commitment and code with values computed from the vector's `handshakeHashHex`, each role alone. (This gap was the blocking finding of WP-1.3o: with a hash of zeros on both sides every other test stays green.) Each runner asserts how many cases it ran.
- Item 35 as far as it belongs to the exchange types: a device in the middle in each of its four places with an injected random source, 1,000 exchanges with different nonces, a generator that throws, a second use of each step, two threads on one step.
- An exchange over a real handshake of both roles gives the same code; two handshakes of the same devices give different codes.
- Planted defects, one at a time in a scratch copy: nonces exchanged, a label missing or wrong, the hash left out of the commitment, a hash of zeros on the initiator, on the responder and on both, a commitment kept by reference, the check skipped or done over a part, the initiator's nonce drawn before the commitment, a code after a mismatch, a step that works twice, a nonce not wiped. Report caught of planted.

## Acceptance

- `cd android && ./gradlew test lint detektMain detektTest ktlintCheck animalsnifferMain checkLicenses` without a failure; `assembleLegacyRelease assembleModernRelease` build; style gate on `android`.
- A search for `fromHandshakeHash` and `WDT SAS v1` in `android/` finds nothing.
- API 19 rules: no `java.util.Base64`, nothing that `animalsniffer` refuses.
- No git writes. Report under 30 lines: what was built, numbers of cases, planted defects, internal hooks, any difference between Rust and the text, NEW DEPENDENCIES (none expected), CHANGED PATHS.
