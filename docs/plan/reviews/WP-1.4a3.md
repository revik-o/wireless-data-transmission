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

## wdt-security-reviewer (opus), round 1: APPROVE (S1 to S3 before the first consumer)
Decoder cost is fine: a full body allocates at most 2.4 MB valid, 3.8 MB malformed, about 2.4 ms. No overflow, no leak found.
- S1 (failure verified): an offer with `totalBytesEstimate` above 2^53-1-128 MiB makes `requiredBytes` exceed the JSON maximum, so the receiver's own `insufficientStorage` decision throws `EncodingException`. Specification: cap `requiredBytes` at 2^53-1, plus a reliability vector; check Rust.
- S2 (verified) `transfer/ManifestEntry.kt:12`: `relativePath` is a plain String beside a checked `displayName`; `File("/save", entry.relativePath)` leaves the folder. A type `UncheckedRelativePath` whose `toString` gives the length only and whose normal exit is a function giving `List<PathComponent>?` by 7.8; raw text only for encoding and for display after 10.1. Same for Rust.
- S3 `message/TransferDecision.kt:13`: N1 rated higher: the hostile receiver sends this message, so `isTrustGranted` is a trap too; use `receiverTrustsOfferSender`. Engine rule: only the side that made the decision writes its trust store.
- S4 (verified): a plain Long sum of `sizeBytes` is negative after 3 batches; the engine needs the checked sum of 7 item 3.
- S5 (count verified): 168 entries of one batch imply 21,336 parent directories; no limit counts them. Specification: count created parents toward the entry limits.
- S6 (verified): `files` with 10,000 items and `totalEntryCountEstimate` 1 passes `meetsClipboardRequirements`; require at least `itemCount` entries.
- 7.8 "logged as hostile input": log the entry index, not the path.

`resumeState`, for the architect: Q1 agreed. Q2 is incomplete:
- `manifestEntryCount` above what was listed is a violation only once the listing is complete: the sender never waits for its commits (7.14), so an honest receiver can know more after a crash. Defer the check of unlisted entries until they are listed.
- Decoding: a partial entry at or above `manifestEntryCount` has no chunk ranges.
- `restartCount`: ranges with a lower count than the sender's are old content, never acknowledged; define a higher count (honest after a lost sender commit).
- An entry whose outcome the sender has journaled keeps it in later reports.
- Pages: ascending order holds across all three arrays together; each page is checked on arrival and stored outside memory, with a deadline for the last page.
- `hashChunk` a few at a time (131,072 outputs for a valid 1 TiB file). A violation ends the transfer, not only the session.
- Q3: also set the schema maximum of chunk indexes to 2^30-1.

## Fix round 1 (2026-12-24), WP approved
- B1, B2, N4, N5, N6 and S3 done. The checks are now `checkAgainstOffer(count, origin)` and `checkAgainstReceiver(streams, origin)` with `MessageOrigin.RECEIVED` or `LOCAL`.
- Reviewer's defects plus 13 new ones 87 of 87 caught, each by a named test (`survivors.log` read by the orchestrator); the engineer's set 121 of 123, two equivalent survivors.
- Orchestrator rerun: protocol 98 and conformance 41 tests, 0 failed, 0 skipped; static checks, checkLicenses and style gate clean. The reviewer had asked for this proof instead of a second review.
