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
