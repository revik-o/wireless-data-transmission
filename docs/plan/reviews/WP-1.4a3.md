# Reviews: WP-1.4a3

## Engineer report summary (wdt-android-engineer, 2026-12-24)
- All nine message types, 1,494 changed lines. New package `transfer/` with the shared parts; suites in `TransferMessageFields.kt`.
- Vectors: 94 of 94 cases of the nine files; json-rules 51, common 13, control-message 7 judged. Unjudged 4, all types of WP-1.4a4 (chunkRejection, chunkAcknowledgementBatch, entryEndBatch).
- Planted defects 121 of 123 caught; both survivors are equivalent (`min(itemCount, 100)` still refuses).
- Checks for the session or engine: `fitsOffer`, `isWithinReceiverStreams`, `meetsClipboardRequirements` (Boolean; Rust returns an error). `EncodingException.messageType` is null for records and connection intents.
- Specification questions, no check added, same as Rust: (1) may `resumeState.partialEntries` repeat an index or be unordered? (2) no rule ties `resumeState` to the manifest, so ranges past `manifestEntryCount` or an entry's chunk count pass. (3) its chunk indexes go to 2^32-1, records stop at 2^30.
- The 7.8 check of `relativePath` is left to the engine: a bad path fails the entry, not the message.
- Orchestrator rerun: protocol 88 and conformance 41 tests, 0 failed, 0 skipped; static checks, checkLicenses and style gate clean.

## wdt-code-reviewer (opus), round 1: REQUEST_CHANGES (B1, B2; no full re-review, show the new tests failing without the rule)
Kotlin against Rust on 120,000 generated bodies: no difference in outcome, readable identifier, separate checks or encoded bytes. Against the generator's reference only B1 differs, in both languages. Own planted defects 56 of 74 caught; the 18 survivors are B2 (14) and N4 (4).

Blocking:
- B1 `message/TransferOffer.kt:30,51`: an `image` offer with `totalEntryCountEstimate` 0 passes `meetsClipboardRequirements()`; section 8 says one file item and one entry, 7.11 step 3 says the estimates are exact. Require exactly 1 entry, with a test. Rust `transfer_offer.rs` has the same fault and no vector covers it.
- B2 `TransferRulesTest.kt`, `TransferBehaviourTest.kt`: the code is correct, but these defects survive; add cases:
  - `failedEntryIndexRanges` accepts 10,000,000
  - a non-integer range bound (`["0",2]`) and a range that is not an array (`[5]`)
  - a wrongly typed `sizeBytes` of an item or `totalEntryCountEstimate` read as absent
  - `restartCount` 3 written as 2 (compare the encoded value)
  - an empty, over-long or untrimmed `relativePath` made malformed or changed (a bad path fails its entry, never the batch)
  - `resumeState` capped at 500 partial entries or 32 ranges (no such cap exists)
  - a `displayName` with a backslash, a control character or outer spaces refused or trimmed (all are valid)

Non-blocking:
- N1 `TransferDecision.kt:13`: `isSenderTrusted` misnames `trustSender`, which is true only when the user chose "Trust this device" on this request. Rename, for example `isTrustGranted`.
- N2 `IndexRange.kt:18`: no count parameter (WP-1.4a4 needs 1 to 32 ranges); the chunk index maximum is private in `PartialEntry.kt:41`; the entry index limit is written three times (`ManifestEntry.kt:60`, `PartialEntry.kt:48`, `ResumeState.kt:70`).
- N3 `record/ManifestEntryShape.kt` (older): `File(-1)` throws IllegalArgumentException; Android providers can report -1 for an unknown size, so the engine handles it before building the entry.
- N4 the builders' list copies (`ManifestBatch.kt:33`, `ResumeState.kt:50`, `OfferedContent.kt:30`) and a `files` offer with a folder have no test.
- N5 `TransferBehaviourTest.kt:73` reads private builder fields by reflection.
- N6 `fitsOffer` and `isWithinReceiverStreams` guard `malformedMessage` rules but return a Boolean that can be ignored: throw ProtocolException when receiving, EncodingException when sending. `meetsClipboardRequirements` stays a Boolean, its answer is `declined`.

`resumeState`, for the architect:
- Q1 repeated or unordered `partialEntries`: strictly ascending, checked in decoding (7.3 step 9 orders them already).
- Q2 decoding: the last completed or failed index is below `manifestEntryCount`, not applied to `partialEntries` (7.13 step 3). Separate check against the sender's manifest before any range is expanded: `manifestEntryCount` at most what was listed, chunk ranges below the entry's chunk count, a directory has none. Without it `[0,4294967295]` on a 1-byte file asks for 4.3 billion `hashChunk` outputs and the sender hangs. Across pages, in the engine: same `manifestEntryCount`, ascending elements, no empty page except the last.
- Q3 no own rule; the check of Q2 covers it.
