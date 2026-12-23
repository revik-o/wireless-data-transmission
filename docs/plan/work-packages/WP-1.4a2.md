# WP-1.4a2: Kotlin `core/protocol` part 2: control message framework, session, call and alert messages, discovery

- Owner agent: wdt-android-engineer
- Lane: A (android)
- Path scope: `android/core/protocol/`, `android/core/conformance/` (protocol suites only), `android/gradle/libs.versions.toml` (only for this module's dependencies)
- Tags: protocol, security
- Depends on: WP-1.4a (30f011e), WP-1.2k
- Size: cap 1,500 changed lines of logic and tests. If the cap comes close, stop after a complete message type with everything green and report the rest.

Part 3 (WP-1.4a3) adds the 18 transfer and clipboard messages on the same framework: `transfer*`, `resumeState`, `manifestBatch`, `chunk*`, `entry*`, `clipboard*`.

## Scope (PROTOCOL.md 1.3, 2, 6, 6.1, 6.2, 8, 9, 11; D-76, D-78, D-81; `docs/protocol/schemas/`)

1. One typed member reader (K7 in `docs/plan/reviews/WP-1.4a.md`): required and optional text, integer range, boolean, enumeration, object, array, identifiers, UTF-8 byte limits. It is given its failure once and never defaults it. `ConnectionIntentDecoder` moves onto it.
2. Decode steps of a control message in the order of 1.3 and 6.2: size, lexical pass, exactly one string `type`, unknown type, members, cross-field rules. The result tells valid, unknown type and malformed apart. A malformed result carries the message type when known and the readable `transferIdentifier` of D-81 (exactly once at top level, UUID form). One accessor gives that identifier; no caller reads it from the member map.
3. Encoding of control messages and of `connectionIntent`, with the project's own writer (D-81, no JSON library). A type that would break a rule on the wire cannot be built or is refused by the encoder with the module's typed error.
4. Message types, immutable, with builders for three or more fields: `error`, `deviceHello`, `capabilitiesUpdate`, `pairingRequest`, `pairingConfirmation`, `pairingResult`, `presenceStatus`, `callCommand`, `callCommandResult`, `callStateChanged`, `phoneAlertSubscription`, `phoneAlertState`, `phoneAlertAcknowledgement`, `phoneMessage`. Unknown error codes, enumeration values and capabilities follow the forward compatibility rules of the specification.
5. A message type of part 3 decodes to an explicit "not implemented yet" result inside the module, never to "unknown type", and the suite lists these types by name so that WP-1.4a3 must empty the list.
6. Discovery payload and datagram decoding (section 2).
7. The missing test R2 of `docs/plan/reviews/WP-1.3h.md`: a zero-length ChunkEnd that had to wait gives the verified result after listing, and the mismatch result with a wrong digest.
8. Phone numbers, contact names, message texts, tokens and codes never appear in `toString`, exceptions or failure messages (tests).

## Conformance

Suites in `core/conformance` for `messages/json-rules.json`, `messages/error.json`, `messages/common.json` and `messages/control-message.json` as far as they concern this part, the files of the 14 types, and `discovery/`. Every valid case is compared with its `decoded` value and encoded again to an equal message. `readableTransferIdentifier` is compared. Counts are pinned. A case that cannot be judged in this part is named in the report with its reason, never skipped silently.

## Tests that prove something

Plant one defect per rule and per compared field in a scratch copy under `~/.cache/wdt-wp14a2` and report caught of planted. Name each survivor.

## Acceptance

`cd android && ./gradlew :core:protocol:test :core:conformance:test detektMain detektTest ktlintCheck animalsnifferMain checkLicenses`; `python3 tools/style-gate/style_gate.py check --changed --scope=android/core`. No emulator run (WP-1.4d). Report under 25 lines: CHANGED PATHS, changed lines, vector counts per file, defect result, commands, differences to Rust, spec questions, not done.

## Amendment 1 (2026-12-24, after review round 1; D-82)

- Runs after WP-1.2l. Discovery is section 3, not 2. The changed-line cap does not apply to this fix round.
- Fix L1 to L8, S1, S2 (size check before the copy), S3, S4 (separate local encoding failure) and S9 of `docs/plan/reviews/WP-1.4a2.md`. S5 to S8 belong to later WPs (FU-95).
- D-82: remove `maximumByteCount` from `ControlMessageType`; `decodeFirstRecord` refuses more than 4,096 bytes before parsing, `error` included; a later `deviceHello` is an ordinary message. A malformed first `error` gives `internalError`. The photo check does not change.
- Tests: a 4,097 byte first `error` is refused, a 4,097 byte later `deviceHello` is valid, a malformed first `error` gives `internalError`.
- The 33 defects of the code review that survived (L1 to L3) must each fail a test now, and so must S1. The reviewer's scripts are `mutate.py` and `mutate2b.py` in `~/.cache/wdt-wp14a2/code-review`. Report caught of planted.
- Read the vectors of WP-1.2l: the first record and stream order cases, and new counts. The datagram rate cases belong to WP-1.5 and the peer text table to the cleaning function WP; name them as not judged.
