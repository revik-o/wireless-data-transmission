# Reviews: WP-1.4a4

## Part 1, engineer report summary (wdt-android-engineer, 2026-12-24)
- 913 changed lines, all seven scope items. All shared cases pass: report-checks 36 of 36, paths/rules 27 of 34 (7 with `existingEntries` need a file store; Rust leaves out the same).
- Interface (package `resume`): `ResumeReportCheck().checkPage(page, journal): ResumePageVerdict` = `Malformed`, `Continues(acceptedPage, nextPageCheck)`, `Completes(acceptedPage)`; a second call throws `IllegalStateException`. `AcceptedResumePage` has an internal constructor.
- Verdicts equal Rust on 40,000 random reports. Planted defects 73 of 73 caught, the list of WP-1.3k included.
- Differences to Rust: the message rules are rechecked by encoding and decoding the page, so a hand-built page over the control JSON limit is malformed too; `StorageSpaceCheck` refuses negative amounts; the `toString` length of a path counts characters, Rust counts bytes.
- Protocol 112 and conformance 41 tests, 0 failed, 0 skipped; static checks, checkLicenses and style gate clean; rerun by the orchestrator.

## Part 1, wdt-code-reviewer (opus), round 1: REQUEST_CHANGES (tests only: B1; no further review, show the new cases failing)
No wrong behavior: own oracle on 300,000 random reports, 200,000 paths, storage amounts and offers, no difference, at most one lookup per partial entry. Planted defects 43 of 49 caught.

Blocking, shared cases for `messages/resumeState.json`, `manifestEntryCount` 5, all malformed (a, c and d also survive in Rust):
- B1a completed `[[2,3]]`, partial entries 3 and 4
- B1b partial entries 3, 1, 4
- B1c partial entry 5 with `[[0,0]]`, then 6 without ranges
- B1d partial entry 7 with `[[0,0]]`
- B1e chunk ranges `[[0,0],[2,1073741824]]`

Non-blocking:
- N1 `resume/ResumeReportCheck.kt:21,34-39`: rechecking by encoding and decoding is sound but more than doubles the cost. Worst page on the JVM 1.2 to 1.4 ms and 1.7 to 3.5 MB, on an API 19 emulator 44 to 55 ms (decoding alone 30 to 44 ms). Plainer: one `internal fun followsMessageRules()` on `ResumeState`, called by `read` and `checkPage`, with the range list rules taken out of `indexRanges`. Accepted, in this round.
- N2 the one-use check is correct, also with two threads. The engine treats any exception of the check as a local failure and ends the session, never as `malformedMessage` (Android SQLite throws `IllegalStateException` too). (WP-1.7)
- N3 `ResumeReportCheck.kt:20`: a separate read and write instead of `compareAndSet` passes every test: add a two-thread test.
- N4 `UncheckedRelativePath` correct; `File(entry.relativePath)` does not compile.
- N5 `StorageSpaceCheck.kt:22`: a negative amount throws; the engine checks a failed free-space reading or an overflowed sum first. (WP-1.7)

## Shared cases after round 1 (wdt-test-engineer, 2026-12-24)
17 new invalid cases (B1a to B1e and 12 from a full pass over list rules): resumeState 29 to 41, manifestBatch 16 to 19, chunkAcknowledgementBatch 15 to 16, entryCompletionBatch 17 to 18. No existing case changed. Rust and Kotlin pass all they decode; Rust pin 406 to 423. 45 planted first-only, last-only or far-past-the-limit defects, all caught.

## Part 1, fix pass (2026-12-24): part 1 approved by code review
- N1: `ResumeState.followsMessageRules()` is the one home, called by `read` and `checkPage`; same answers as before on 300,000 random hand-built pages. Worst page on the JVM 1.54 ms and 3.5 MB to 0.17 ms and 0.63 MB.
- N3: two-thread test without a sleep; correct code 0 failures in 140 runs; the defect is caught on 2 and 16 cores, not on 1.
- B1a to B1e each fail their shared case; planted defects 93 of 93 caught. The Rust pin is 423.
- Orchestrator rerun: protocol 113 and conformance 41 tests, Rust workspace, static checks, checkLicenses, style gate and vector check: all pass.
- For part 2: `indexRanges` only reads pairs now; each message applies `followsRangeListRules(maximum)` itself.

## Part 2, engineer report summary (wdt-android-engineer, 2026-12-24)
- Nine messages, 1,815 changed lines. `EntryIndexRanges` and `ChunkIndexRanges` are built only by a checked factory; `ResumeState`, `PartialEntry` and the acknowledgements take them. `NotImplemented`, `typesNotYetDecoded` and the unjudged code are gone.
- All 423 cases of the 36 `messages/` files pass, none unjudged.
- Against Rust: 900,000 random bodies of the nine types, outcome, readable identifier and encoded bytes identical; 200,000 resume reports identical.
- Planted defects 195 of 199 caught; the 4 survivors change nothing (the parser refuses negative numbers; at least one item is listed).
- `MAXIMUM_ACKNOWLEDGEMENT_BATCH_CHUNKS` serves both limits of 32, `MAXIMUM_OFFER_ITEMS` serves `fileItemCount`.
- Protocol 126 and conformance 40 tests, 0 failed, 0 skipped; static checks, checkLicenses, style gate clean; rerun by the orchestrator.

## Part 2, wdt-code-reviewer (opus), round 1: REQUEST_CHANGES (tests only: B1 to B6; no second full round, the rows and a green run are enough)
No defect in the main code: 299,992 random bodies judged by the JSON schemas and the cross-field rules of the generator, not by Rust: 0 differences. No unchecked range list gets in. Planted defects 43 of 56 caught. The rows are in `~/.cache/wdt-wp14a4/code-review` (`ZzRowsTest.kt` and `ResumeReportCheckTest.kt` under `copy/`).

Blocking, test rows (`EntryRulesTest.kt`, `ResumeReportCheckTest.kt`):
- B1 `entryRestart.sizeBytes` 0 and 9007199254740991 valid
- B2 file item `sizeBytes` 0 and 9007199254740991, `createdAtEpochMilliseconds` 0 valid
- B3 a clipboard body of exactly 65,518 bytes; text ` a ` unchanged after decoding and encoding
- B4 `savedRelativePath` ` ../a ` valid and unchanged
- B5 two elements with the same `entryIndex` kept, one case for each of the three batches
- B6 `followsMessageRules`: `partial(-1)` alone, and `partial(1, restarts = 4), partial(2)`

Non-blocking:
- N1 split the shared limits: `MAXIMUM_ACKNOWLEDGEMENT_BATCH_CHUNKS` is a tunable batching policy (7.10) and also the wire limit in `ChunkAcknowledgementBatch.kt:27` and `ChunkAcknowledgement.kt:19`; `MAXIMUM_OFFER_ITEMS` serves `fileItemCount` in `ClipboardContent.kt:63`. Rust separates both.
- N2 `transfer/Blake3Digest.kt` prints the full digest, which can identify a known file: type name only.
- N3 (engine, specification) `[[0,1073741823]]` and chunks past the count of the entry are valid in an acknowledgement in both languages; the engine intersects ranges with its unacknowledged window and never expands them; consider a sentence in PROTOCOL.md.
- N4 (clipboard UI) a link address may be any text, also `javascript:`; the code that opens links checks the scheme.
- N5 (session brief) `ClipboardFilesRequest` has a `transferIdentifier` but is not a `TransferMessage`.

## wdt-security-reviewer (opus), parts 1 and 2, and Rust acb7341: APPROVE
S1, S2 and N1 are closed in Kotlin; the one-use check holds with two threads (100,000 checks). 600,000 wrong local values: refused with `EncodingException` or sent and read back equal, none sent changed. Rust worst page 4.3 to 0.46 ms, verdicts unchanged.
- X1 worst body of all nine messages: a small valid message with 65 KB of ignored members, 1 to 2.3 ms and 3.1 MB on the JVM; about 1.5 to 2 MB/s fill one core of an old phone (inferred). `json/StrictJsonParser.kt` builds objects for members nobody reads; check them without keeping them. (FU-105)
- X2 `message/ControlMessage.kt` caches the encoded body on the first `equals` or `hashCode`, a second copy of a clipboard text as long as the message lives. The clipboard WP copies a `ClipboardItem` into a history type of its own, so that "clear all" and retention remove every copy. (FU-104)
- N2 in this round. N3 rated higher: a rule before WP-1.6 and WP-1.7, ranges of an acknowledgement are intersected with the unacknowledged chunks of the stream and never expanded, with one shared vector. (FU-103)
- N1 before anyone tunes the batch size: lowering the constant would refuse honest peers.

## Part 2, fix pass (2026-12-24), WP approved
B1 to B6, N1 and N2 done; the 13 defects of the review each fail a named test. Orchestrator rerun: protocol 130 and conformance 40 tests, Rust workspace, generator tests, static checks, checkLicenses, style gate and vector check: all pass.
