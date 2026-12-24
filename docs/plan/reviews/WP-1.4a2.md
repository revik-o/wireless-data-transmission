# Reviews: WP-1.4a2

## Engineer report summary (wdt-android-engineer, 2026-12-23)
- All 8 scope items done. Size: about 2,550 added lines against the cap of 1,500; the engineer did not stop at the cap. Accepted by the orchestrator, because the code is complete and green; the WP-1.4a3 brief gets a hard stop.
- Vectors pass, counts per file: json-rules 41, error 10, common 4, control-message 5, deviceHello 14, capabilitiesUpdate 6, pairingRequest 19, pairingConfirmation 4, pairingResult 9, presenceStatus 7, callCommand 7, callCommandResult 6, callStateChanged 8, phoneAlertSubscription 3, phoneAlertState 5, phoneAlertAcknowledgement 2, phoneMessage 8, discovery payloads 25, datagrams 14; the files of WP-1.4a unchanged.
- 25 cases not judged yet (pinned and named by the suite), because they need part 3 types: json-rules 16, 32 to 39, 48 to 50, 52; common 0 to 8, 13; control-message 0, 5 (all 0-based).
- Planted defects: 125 of 125 in the final run; the first run had 12 survivors.
- Protocol 58 tests, conformance 41, 0 skipped; static checks, checkLicenses and style gate pass.
- `core/conformance/.../json/JsonObject.kt` members are now public (outside the suites).

## Open questions for wdt-architect
- A1 43,692 base64 characters without padding decode to 32,769 bytes, above the 32,768 byte JPEG limit of sections 6 and 8, but `callStateChanged.json` expects valid. Kotlin follows the vector (character limit only).
- A2 Does the 4,096 byte limit cover a later `deviceHello`? Kotlin: yes, malformed. Rust: only the first is checked.
- A3 `decodeFirstRecord` in Kotlin also accepts the responder's `error`; the first-record codec of Rust accepts only `deviceHello`.
- A4 The Kotlin encoder refuses any rule break by decoding its own output; the Rust encoder checks only the size.

## wdt-code-reviewer (opus), round 1: REQUEST_CHANGES (tests only, no defect in the decoding code)
Paths: PM = `android/core/protocol/src/main/kotlin/com/revik/wdt/protocol`, PT = the same package under `src/test`, CS = `android/core/conformance/src/main/kotlin/com/revik/wdt/conformance/suites`.
Own planted defects: 78 of 111 caught; all 33 survivors fall under L1 to L3. Differential run of 60,000 random bodies against the reference classifier of the vector generator: no difference.

Blocking:
- L1 PM/message/ControlMessageDecoder.kt:49: returning `Malformed(type, null)` when a member rule breaks leaves all tests green. An `error` with an unknown `code` and a readable identifier would then not end its transfer (6.2 rules 4 and 5). Test `{"type":"error","code":"nonsense","transferIdentifier":U}`: expect identifier U and `handledAsError` with U.
- L2 PT/message/ControlMessageRulesTest.kt:72: required members are mostly unproven; 26 survived when made optional with a default: callIdentifier (3 types), messageIdentifier, alertIdentifier, command (2), outcome, callState, presence visibility, trusted, callEventsShared, messageEventsShared, senderAddress, messageText, receivedAtEpochMilliseconds, protocolVersion, maximumParallelStreams, deviceKind, operatingSystemVersion, applicationVersion, capabilities; discovery: tcpPort, visibility, networkMedium, announcementSequence. One table test: remove each required member from a canonical body of each type and of the discovery payload; expect malformed or dropped.
- L3 wire names without a test; a typo survived in `desktop` (DeviceKind), `unknown` (NetworkMedium), `2.4GHz`, `6GHz` (WifiBand), `active`, `ended` (CallState). Pin the full wire-name list of each enumeration to literals.

Non-blocking:
- L4 CS/ControlMessageVectorSuite.kt:17: `fileNames` is separate from the type list; a type can be removed from `typesNotYetDecoded` without its vector file ever running. Derive the files from `ControlMessageType` minus the listed types.
- L5 PM/message/ControlMessage.kt:17: equality compares encoded bytes, so set order counts (`CapabilitiesUpdate`, `PhoneAlertState`); a send-on-change comparison would resend unchanged state, and each comparison writes both bodies.
- L6 PM/message/PhoneMessage.kt:34, PhoneAlertState.kt:22, device/DeviceDescription.kt:33: the builder silently defaults required wire fields (a forgotten `isTextTruncated` sends a cut message as complete). Require them.
- L7 PM/error/ErrorCode.kt:49: `fromWireName` has no caller; the name lookup is repeated in ControlMessageDecoder.kt:15, CapabilityMembers.kt:15, PhoneAlertState.kt:49 and MemberReaderExtensions.kt:33. One shared function.
- L8 CS/MessageFields.kt: four groups with `else -> error(...)` lose the exhaustive `when` of the sealed class. One exhaustive `when`, split per feature.

For WP-1.4a3: `itemIndex` below the offer's `itemCount` and streams at most the receiver's own `deviceHello` value need context that `decode` lacks; plan a separate check like Rust's `check_against_offer`. Measure `manifestBatch` encoding on API 19 in WP-1.4d (about 0.5 ms to write and to parse 62 KB on the JVM).
Facts: A1 Rust and the schema also check only characters. A2 section 6 says "At most 4,096 bytes" for the message, section 8 lists it without "first", 4.3 names only the first. A3 4.3 reads "must be `deviceHello`, or `error` from the responder", as Kotlin does.
The 25 unjudged cases: every reason is true. L1 to L3 need no full re-review: show that the survivors fail a test.

## wdt-security-reviewer (opus), round 1: REQUEST_CHANGES (S1 only)
400,000 rounds of mutated messages, datagrams, intents and random bodies on JVM 17, not API 19: only `ProtocolException`; no secret in `toString`; 100,000 hostile texts read back identically in Python's JSON parser.

Blocking:
- S1 (verified) PM/message/ControlMessageDecoder.kt:29: `decodeFirstRecord` parses up to 65,518 bytes before the 4,096 byte limit is looked at (4.3: "checked before decoding"). Any unknown device reaches this before trust; one 64 KB first record allocates 3.9 MB. Refuse above 4,096 bytes before `decode`, a first `error` included. Test: a 4,097 byte first `error` from the responder is refused. No full re-review: show the test failing without the check.

Non-blocking:
- S2 PM/discovery/DiscoveryDatagramDecoder.kt:16: copies an oversized payload before the size check; check first. Discovery WP: 1,207 byte buffer, source address check (section 3 rule 7) before decoding, a cap on decodes per second.
- S3 PM/json/StrictJsonParser.kt:39: every object allocates a `TreeSet` for repeated names (64 KB of `{}` becomes 4 MB). Create it on the first repeat.
- S4 PM/message/ControlMessageEncoder.kt:10,12: a bad local value throws the same `ProtocolException(MALFORMED_MESSAGE)` as hostile peer input. Use a separate failure for local encoding. Alert WP: do the 6.1 rule 7 cut and drop an alert that cannot be encoded.
- S5 peer names and texts arrive with NUL, ESC, newlines, U+202E, U+2028, blanks or 63 combining marks, as the specification allows, and are plain `String` (DeviceDescription.kt:10,13, PhoneMessage.kt:13,15, CallStateChanged.kt:14). Before the first UI WP: one shared cleaning function or a peer-text type; the UI handles blank names and limits lines and height.
- S6 PM/message/ErrorMessage.kt:15, CallCommandResult.kt:15: `detail` may only be logged escaped and never shown; the type of S5 should cover it.
- S7 PM/message/ControlMessageDecoder.kt:24, for WP-1.4c: the caller must end the handshake on any first `error` and compare `protocolVersion` with the preamble; a result type "hello or refused" would enforce the first.
- S8 PM/message/ControlMessage.kt:17, for WP-1.4c: `PairingRequest` equality is not constant time; compare `PairingToken` values only.
- S9 PM/json/JsonValue.kt:5: `members` is public, so other modules can bypass `readableTransferIdentifier()`. Restrict it if the conformance module allows.
- L6 is more severe for `isTextTruncated`: fix it in this round. L1 also matters for security.
- Outside scope: Rust `phone_message.rs:6`, `call_state_changed.rs:6`, `control_message.rs:12` derive `Debug`, which prints numbers, names and texts; Kotlin redacts. No log call found. Rust WP: redacting `Debug`.

A1 to A4: no exploitable difference. For wdt-architect:
- T1 section 10 "Names from peers" omits `phoneNumber`, `operatingSystemVersion` and `messageText`; decide on U+061C, U+200E, U+200F, U+2028, U+2029 and zero-width characters (D-62 point 1 does not cover them).
- T2 section 8 has no limit on received datagrams decoded per second; add one, in total and per source address.
- T3 (inferred) a 32 KB contact photo can declare huge pixel dimensions; the computer should check the JPEG header and cap width and height before decoding.
- T4 state whether the 4,096 byte limit covers a first `error` (1,024 control characters in `detail` encode to 6,144 bytes). Recommended: yes, as Rust does.

## wdt-architect on A1 to A4 and T1 to T4 (2026-12-24)
Settled in D-82 and PROTOCOL revision "2026-12-23, FU-93".

## Engineer fix round 1 (wdt-android-engineer, second engineer, 2026-12-24)
- L1 to L8, S1 to S4, S9 and the D-82 changes done. S5 to S8 left for later WPs (FU-95).
- Production changes beyond the tests: `EncodingException` for local faults, sets written in declaration order with a cached body for comparison, four sealed interfaces per feature (detekt rejects one 14-branch `when`), `members` internal, one `named()` lookup, 4,096 byte check before decoding a first record.
- Planted defects: the reviewer's 111 of 111 caught, 31 of 31 new ones caught (one survived first and got a boundary test). Four reviewer defects were re-expressed because the code changed.
- `messages/first-record.json` 25 of 25. Not judged: the peer text table, the datagram rate cases, and the same 25 part 3 cases.
- Protocol 75 tests, conformance 41, 0 failed, 0 skipped; static checks, checkLicenses and style gate pass. No emulator run.

## wdt-code-reviewer (opus), round 2: APPROVE
Own new defects 16 of 20 caught; survivors are M1 to M3 (test gaps in correct code). Fuzz against the reference classifier: 20,000 bodies and 17,494 first records from each side, no difference. The new production code is sound.
Before the commit:
- M1 `StrictJsonParser.kt`: keeping only the first or last repeated name survived. Assert `repeatedNames` of `{"a":1,"a":2,"b":1,"b":2}` equals {a, b}.
- M2 `WireNamed.kt`, `named()`: ignoring case survived. Type `Error` is unsupported, code `Busy` malformed.
- M3 `ControlMessage.kt` equality: comparing only the body length survived. Battery 42 and 43 differ.
- M4 allocation tests: raise the limit from 64 KB to 1 MB (the defects allocate 1.9 MB or more), and assert once that a known array is measured, because a JVM without the counter returns -1 and the test would pass unchecked.
- M5 `withoutOrder` in MessageOutcomes.kt is not needed; remove it.
Later: name the message type in `EncodingException`; `RecordCodec.encode` still throws ProtocolException for local faults; do not compare or hash queued photo alerts on API 19 (up to 65 KB held per compared message); `TextVectorCase` lacks `nothingToSee` (cleaning function WP).

## M1 to M5 done (2026-12-24), WP approved
Each surviving defect now fails a test, and the allocation tests fail when the counter returns -1. Protocol 78 tests, conformance 41, 0 failed, 0 skipped. The security reviewer checks S1 to S4 and S9 together with WP-1.3i before the push.
