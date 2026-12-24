# WP-1.4a3: Kotlin `core/protocol` part 3: offer, manifest, resume and transfer control messages

- Owner agent: wdt-android-engineer
- Lane: A (android)
- Path scope: `android/core/protocol/`, `android/core/conformance/` (protocol suites only)
- Tags: protocol, security
- Depends on: WP-1.4a2 (d17ecef), vectors at a3d9306
- Size: hard stop at 1,500 changed lines of logic and tests together (`git diff --numstat` plus untracked files). At 1,300 lines finish the current message type, make everything green, stop and report the rest. Do not go on, even if little is left.

The other nine messages (`chunkAcknowledgementBatch`, `chunkRejection`, `entryEndBatch`, `entryCompletionBatch`, `entryRestart`, `entryRestartRequest`, `entryUnavailable`, `clipboardItem`, `clipboardFilesRequest`) are WP-1.4a4.

## Scope (PROTOCOL.md 1.3, 6, 7, 7.3, 7.8, 7.12, 7.14, 8, 9; D-76, D-78, D-81, D-82; `docs/protocol/schemas/`)

1. Nine message types on the framework of WP-1.4a2, immutable, builders for three or more fields, decoder and encoder: `transferOffer`, `transferDecision`, `manifestBatch`, `resumeState`, `transferPause`, `transferContinue`, `transferResumeRequest`, `transferCancel`, `transferCompleted`. Shared parts (offer items, manifest entries, partial entries, index ranges, digests, path components) are types of their own, because WP-1.4a4 and the transfer engine use them again. Reuse `record/ManifestEntryShape.kt` and `ChunkEnd` where they already hold the rule; one rule has one home.
2. Cross-field rules of the specification are checked on decoding and on encoding. A local message that breaks one is refused with `EncodingException`, never sent.
3. Rules that need another message are separate checks that the session or engine calls, not part of decoding: `manifestBatch` item indexes against the offer (Rust: `ManifestBatch::check_against_offer`), and those of `resumeState` against the manifest if the specification asks for them. Compare with `desktop/crates/wdt-protocol/src/{manifest_batch,manifest_view,cross_field_rules,resume_state}.rs` and report every difference.
4. Path components: exactly the lexical rules of the schema and 7.8 that belong to decoding. Mapping names for the receiver (7.9) is not part of this WP.
5. Left over from WP-1.4a2 (FU-95): `EncodingException` carries the message type, never content; `RecordCodec.encode` reports a local fault with `EncodingException` instead of `ProtocolException`.
6. File names, paths, titles, device names and text content never appear in `toString`, exceptions or failure messages (tests). Rust prints only type names, indexes and lengths.
7. No decoder allocates from a count or size that the peer only claims. Lists are bounded before their elements are built.

## Conformance

Suites for the nine files (94 cases) and for the cases of `messages/json-rules.json`, `messages/common.json` and `messages/control-message.json` that become judgeable. Every valid case is compared with its `decoded` value in every field and encoded again to an equal message. Remove the nine types from `typesNotYetDecoded`; the nine of WP-1.4a4 stay. Counts are pinned, unjudged cases named with their reason.

## Tests that prove something

Plant one defect per rule and per compared field in a scratch copy under `~/.cache/wdt-wp14a3` and report caught of planted. Name each survivor. The same limits need a test on both sides of the boundary.

## Acceptance

`cd android && ./gradlew :core:protocol:test :core:conformance:test detektMain detektTest ktlintCheck animalsnifferMain checkLicenses`; `python3 tools/style-gate/style_gate.py check --changed --scope=android/core`. No emulator run (WP-1.4d). Report under 25 lines: CHANGED PATHS, changed lines, vector counts per file, defect result, commands with results, differences to Rust, specification questions, not done.

## Amendment 1 (2026-12-24, after review round 1)

- Fix B1, B2, N4, N5 and N6 of `docs/plan/reviews/WP-1.4a3.md`. N1 becomes S3: rename `isSenderTrusted` to `receiverTrustsOfferSender`.
- N6: `fitsOffer` and `isWithinReceiverStreams` throw `ProtocolException` for a received message and `EncodingException` for a local one, as one check each with an explicit caller choice.
- Not here: N2 and S2 (WP-1.4a4), N3 (FU-102), S1, S5, S6 and Q1 to Q3 (FU-100).
- The size cap does not apply to this fix round. Every survivor of the code review (B2, N4) must fail a named test.
