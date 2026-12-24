# Reviews: WP-1.4a3

## Engineer report summary (wdt-android-engineer, 2026-12-24)
- All nine message types, 1,494 changed lines. New package `transfer/` with the shared parts; suites in `TransferMessageFields.kt`.
- Vectors: 94 of 94 cases of the nine files; json-rules 51, common 13, control-message 7 judged. Unjudged 4, all types of WP-1.4a4 (chunkRejection, chunkAcknowledgementBatch, entryEndBatch).
- Planted defects 121 of 123 caught; both survivors are equivalent (`min(itemCount, 100)` still refuses).
- Checks for the session or engine: `fitsOffer`, `isWithinReceiverStreams`, `meetsClipboardRequirements` (Boolean; Rust returns an error). `EncodingException.messageType` is null for records and connection intents.
- Specification questions, no check added, same as Rust: (1) may `resumeState.partialEntries` repeat an index or be unordered? (2) no rule ties `resumeState` to the manifest, so ranges past `manifestEntryCount` or an entry's chunk count pass. (3) its chunk indexes go to 2^32-1, records stop at 2^30.
- The 7.8 check of `relativePath` is left to the engine: a bad path fails the entry, not the message.
