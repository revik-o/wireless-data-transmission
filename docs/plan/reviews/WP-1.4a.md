# Reviews: WP-1.4a

## Engineer report summary (wdt-android-engineer, 2026-12-23)
- PARTIAL at the size cap (about 1,824 added lines). Done: records, frames and stream order, JSON lexical pass, `connectionIntent` decoding, QR and address rules, limits, error codes. Not done: control messages (WP-1.4a2, WP-1.4a3), discovery decoding and `connectionIntent` encoding (WP-1.4a2).
- Vectors passed: records 76/76, frames 7/7, stream-order 31/31, connection-intent 37/37, QR codes 112/112, addresses 46/46, listener-addresses 16/16.
- `:core:protocol:test :core:conformance:test detektMain detektTest ktlintCheck animalsnifferMain`, `checkLicenses`, style gate: pass.
- Hand-written decoder instead of kotlinx.serialization (allowed by the brief). bcprov-jdk15to18 1.87, already in the catalog, becomes a shipped dependency of `core/protocol` for BLAKE3.
- `core/conformance/.../json/JsonObject.kt` got two accessors, outside the suites.

## Open questions for wdt-architect
- A1 Rust against the spec (by reading): `lexical_scan.rs` drops unpaired surrogates from member names, so `"ty\ud800pe"` beside `"type"` counts as a repeated `type` (protocolViolation). By PROTOCOL 1.3 it is a different name.
- A2 Rust against the spec: `chunk_end.rs` refuses `chunkLength` above 8 MiB at layout; section 5 does not list that. Kotlin refuses it at the manifest check, so an unlisted entry waits first. Which is right?
- A3 Is the QR scheme case-sensitive? Both implementations require lowercase `wdt://pair?`.
- A4 PROTOCOL 1.3 and CROSS_LANGUAGE_NETWORKING section 3 describe kotlinx.serialization settings; the Kotlin decoder is hand-written.
- A2 addition: Kotlin accepts `chunkLength` 2^32 - 1 for an unlisted entry (`WAITS_FOR_ENTRY`) and also encodes such a ChunkEnd.
- A5 ARCHITECTURE.md:38 puts BLAKE3 in `core/transfer` and D-42 puts Bouncy Castle in `core/crypto`; this WP adds both to `core/protocol`. Rust `wdt-protocol` also hashes there. Confirm, then update ARCHITECTURE and VERSION_BASELINE:255.
- A6 With a chunk open, a segment of another, unlisted entry returns `WAITS_FOR_ENTRY`; section 7 item 5 reads as an immediate violation. Rust checks in the same order (by reading). No vector covers it.
- A7 6.2 item 3 "readable `transferIdentifier`" is undefined for a repeated identifier or a body with a lone surrogate. Rust re-reads the body with serde_json (`session_reader.rs:218`), which should fail on a lone surrogate; Kotlin keeps the members, so the answers may differ (by reading, not run).

## wdt-code-reviewer (opus), round 1: REQUEST_CHANGES
Paths: PM = `android/core/protocol/src/main/kotlin/com/revik/wdt/protocol`, PT = the same package under `src/test`, CS = `android/core/conformance/src/main/kotlin/com/revik/wdt/conformance/suites`. "Survived" = the seeded defect left `:core:protocol:test` green (9 of 11 survived).

Blocking:
- K1 PM/json/JsonDocument.kt:3, PM/json/StrictJsonParser.kt:42: a repeated `type` cannot be told from any other repeated name. `{"type":"a","\u0074ype":"b"}` and `{"type":"b","x":1,"x":2}` both return type `b`, `followsLexicalRules=false`. PROTOCOL 1.3 wants `protocolViolation` for the first and `malformedMessage` for the second (json-rules cases 04 and 16). Enforce or expose "exactly one string `type`" for control messages, not for `connectionIntent`, with a test. Rust: `requires_type_member`.
- K2 CS/ConnectionIntentVectorSuite.kt:27: a missing `decoded` counts as a pass, and only 1 of 14 valid cases has one. Survived: `streamIndex` always 1; `pairingToken` always dropped. Compare every valid case with values read from its `json` by the conformance reader; fail if there is nothing to compare.
- K3 PM/record/StreamOrderChecker.kt:14: the section 5 rule "no DataSegment or ChunkEnd on a presence session or one without a transfer" is untested in production code; CS/RecordVectorSuite.kt:65 re-implements the decision and returns "protocolViolation" itself. Survived: check removed. One production check that the suite and `StreamOrderChecker` both call, or test the checker directly.
- K4 PT/json/StrictJsonParserTest.kt:27: scanner rules unproven. Survived: depth limit 9; depth limit 7; raw control characters accepted in strings; `\b` decoded as `b`; TAB no longer whitespace. Test 8 levels valid and 9 refused (top level and inside an unknown member), raw TAB and U+001F, each escape's decoded value, all four whitespace characters. Assert the `failure` value, not only the exception type.
- K5 CS/VectorSuiteReport.kt:18: a case that throws anything but `ProtocolException` aborts the run unnamed; ordinary failures lack file, expected and actual outcome. Catch per case, record path, case name, expected and actual, carry on.

Non-blocking:
- K6 PM/error/ProtocolCheck.kt:5: `failure` defaults to `PROTOCOL_VIOLATION`; a forgotten argument would close the session instead of answering `malformedMessage`. Remove the default.
- K7 PM/intent/ConnectionIntentDecoder.kt:53: `textOf`, the integer cast and `invalid()` are private here. WP-1.4a2 starts with one typed member reader (required or optional text, integer range, boolean, enum, object, array, UTF-8 byte limits) that is given its failure once; catch-and-remap (line 27) cannot be reused.
- K8 PM/record/ManifestEntryShape.kt:6: `sizeBytes` unchecked; `File(Long.MAX_VALUE).chunkCount` overflows to 1, and -1 also gives 1. Require 0 to 2^53 - 1.
- K9 PM/ProtocolLimits.kt, PM/ProtocolTimeouts.kt: no test (survived: idle silence 12 s instead of 120 s). Missing and not message fields: handshake message lengths, starting streams (2), untrusted streams (1), third-stall limit, 15 s final move retry, 1 discovery reply per address per second.
- K10 PM/ProtocolTimeouts.kt:19,29,38: two percentages and a retry count belong in `ProtocolLimits`.
- K11 CS/PairingVectorSuite.kt:70: in `addresses.json` any non-valid scan passes for `addressNotLocal`. Compare the exact outcome.
- K12 PT/record/RecordCodecTest.kt:9: add encoder cases for `entryIndex` 10,000,000, a segment ending past 8 MiB, a digest that is not 32 bytes.

Design answers: all 325 cases run, none skipped, counts pinned per file; keep both JSON readers (D-77); the hand-written decoder is a sound base once K1 is fixed (strict UTF-8, depth checked before recursion, `TreeMap`, no quadratic path, 60 to 69 KB bodies in 1 to 15 ms on the JVM); animalsniffer passes, no emulator run or APK build.

## wdt-security-reviewer (opus), round 1: APPROVE
Ran on JVM 17, not API 19: 300,000 cases each for JSON plus connectionIntent, records, QR and address policy, 75,000 stream sequences: only `ProtocolException` thrown. The same cases through Rust differ only in A2 and K1. Bouncy Castle BLAKE3 equals the Rust crate on 24 bodies.

Non-blocking:
- N1 PM/identity/PairingToken.kt:4, PM/intent/ConnectionIntent.kt:7: `==` on the token is String equality; a later comparison would break D-06 rule 7 unnoticed. Normal class with a full-length `equals`, or require the `core/crypto` comparison in the 1.4b and 1.4c briefs.
- N2 PM/identity/PairingToken.kt:7: redaction works but has no test. Add one.
- N3 PM/network/LocalSubnet.kt:8: a prefix of -1 or 33 throws IllegalArgumentException. The interface adapter must skip such an entry.
- N4 PM/network/LocalAddressPolicy.kt:3: takes bare subnets, so only ListenerAddressSelector filters on `isUp`. Take `InterfaceAddress`. The check must also run right before connect with current interfaces.
- N5 PM/json/JsonNumberScanner.kt:29: a 64 KiB body of one-digit numbers allocates about 4 MiB. Slice the text.
- N6 PM/json/StrictJsonParser.kt:101: public `parse` has no size limit. Take the maximum as a parameter.
- N7 Gradle has no advisory check in CI; Bouncy Castle now ships. Add an OSV check to FU-54.
- K8 is a guard only: JSON integers are capped at 2^53 - 1, so the wire cannot reach it.

On the architect questions: no exploitable difference. A1 (Rust run): both refuse; Rust also takes a lone `"ty\ud800pe"` as `type` and answers malformedMessage instead of ending the session. A2: recommends immediate refusal above 8 MiB, Kotlin changes. A7 is a low-severity Rust defect: an `error` with a lone surrogate or `1e999` fails the serde_json re-read, so Rust answers an `error` with an `error` (against 6.2 item 4) and loses the transferIdentifier; take both members from the lexical pass.
- T1 (inferred) section 5: on stream 0 a segment for an unlisted entry can never resolve, because the manifest batch would arrive on the same stopped stream; only the 60 s silence timeout ends it. Consider an immediate protocolViolation in both languages.
- T2 State that after WAITS_FOR_ENTRY the caller keeps exactly that one record, reads nothing more and submits it again.

## wdt-architect on A1 to A7, T1, T2 (2026-12-23)
Settled in D-81 and PROTOCOL revision "2026-12-23, WP-1.4a".

## Engineer fix round 1 (2026-12-23)
- K1 to K6, K8 to K12, N1, N2, N4 to N6 and the D-81 rules fixed. K7 deferred to WP-1.4a2, N3 to WP-1.5, N7 to FU-92.
- Vectors: records 81/81, frames 7/7, stream-order 39/39, connection-intent 37/37, QR codes 114/114, addresses 46/46, listener-addresses 16/16.
- 22 of 22 planted defects caught, including the 9 that survived round 1.
- Protocol 30 tests, conformance 39, static checks and style gate pass.

## wdt-code-reviewer (opus), round 2: REQUEST_CHANGES (test only, production code correct)
41 of 42 planted defects caught (9 of 9 round 1 survivors, 32 of 33 new ones).
- K13 (blocking) `StreamOrderChecker.kt`, `requireStreamOrder`: no test covers the `chunkIndex` half of "the record belongs to the open chunk". Without it, a segment of chunk 1 at the offset where chunk 0 stands is hashed into chunk 0, so chunk 0 could count as verified with bytes missing on disk. Test the checker with a DataSegment and a ChunkEnd of chunk 1 whose offset or length equals the bytes received (entry above 8 MiB), both `protocolViolation`, and add both cases to `records/stream-order.json`. No full re-review: show that the removed check fails a test.
- K14 (non-blocking) `VectorSuiteReport.kt`: `expectationOf` runs outside `runCatching`, so a case with a missing expected member aborts the run unnamed.
- For WP-1.4a2: `members` keeps the last value of a repeated name; add one accessor for the readable `transferIdentifier`, and run json-rules.json and error.json in the suite.

## Fix round 2 (2026-12-23): K13 and K14 fixed, WP approved
- Without the chunkIndex check 2 checker tests and 2 vector cases fail; without the received-bytes check of ChunkEnd 1 checker test and 2 vector cases fail. This is the proof the reviewer asked for instead of a re-review.
- Rerun by the orchestrator: protocol 33 tests, conformance 40, 0 failed, 0 skipped; checkLicenses passes. Stream-order 42/42.
- The security reviewer checks the N fixes together with WP-1.3h before the push.
