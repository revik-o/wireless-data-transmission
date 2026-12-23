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
