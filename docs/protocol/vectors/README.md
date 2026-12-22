# Conformance vectors

Owner of the list: `wdt-architect` (PROTOCOL.md section 11). Owner of the files: `wdt-test-engineer`, who writes them in WP-1.2 with the independent generator in `tools/vector-generator/`. Both implementations run every file: the Rust crates in `cargo test`, the Kotlin modules in their JVM tests and, through `core/conformance`, on the API 19 emulator (D-77).

This list is complete for protocol version 1 as of WP-1.1 (2026-12-22); WP-1.1b added the JSON rule cases from the decoder research (D-76 status note), and WP-1.2a the formats and cases of D-78. A vector that the list does not name may be added; a case that the list names may not be dropped without a decision entry.

## Layout

| Folder | PROTOCOL.md section 11 items | Content | Status |
|---|---|---|---|
| `noise/` | 1, 13, 14, 15 | Official Noise vectors with their license notice, fixed-key handshakes, hostile public keys (exists), handshake limits and tampering | `connection-intent.json` generated (WP-1.2a); the rest pending WP-1.2b |
| `sas/` | 2 | RFC 5869 cases, then handshake hash to code | generated (WP-1.2a) |
| `records/` | 3, 11 | Record encodings, malformed records, stream order | pending WP-1.2b |
| `messages/` | 4, 16, 17, 18 | One file per schema, cases below | generated (WP-1.2a) |
| `discovery/` | 5, 28 | Datagram payloads | generated (WP-1.2a): `payloads.json` and `datagrams.json`; caps and rates pending WP-1.2c (`scenarios/`) |
| `paths/` | 6, 10 | Path rules and name mapping | generated (WP-1.2a); long components (BLAKE3 suffix) pending WP-1.2b |
| `digests/` | 7, 9 | Chunk and entry digests | pending WP-1.2b |
| `resume/` | 8, 11 | Journal states and `resumeState` pages | generated (WP-1.2a); journal states with digests pending WP-1.2b |
| `qr/` | 29 | QR URIs against the grammar of 4.5, and QR hosts and manual addresses against the local address rule of 4.6 | generated (WP-1.2a) |
| `trace/` | 27 | Trace lines and trace sequences | generated (WP-1.2a) |
| `reliability/` | 12, 16, 20, 21 to 26 | Transfer state machine sequences in the format of PROTOCOL.md 7.14 (for items 16 and 20 only the parts that item names) | pending WP-1.2c |
| `scenarios/` | 5, 16, 17, 19, 20 | Session-level scenarios in the format below: discovery caps and replies, clipboard requests and decisions, phone alerts, pairing, trust and session purposes | pending WP-1.2c |
| `export/` | none | Trust export files (WP-7.4, PAIRING.md section 5) | pending WP-7.4 |

## Message vector format

`messages/<type>.json` (and `discovery/payloads.json`, `trace/lines.json`, `noise/connection-intent.json`):

```json
{
  "vectorSet": "controlMessages",
  "schema": "transferDecision.schema.json",
  "generatedBy": "tools/vector-generator/generate_vectors.py",
  "protocolRevision": "2026-12-22, WP-1.2a",
  "cases": [
    {
      "name": "accepted for an unknown sender",
      "json": "{\"type\":\"transferDecision\",\"transferIdentifier\":\"6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b\",\"decision\":\"accepted\",\"trustSender\":false,\"maximumParallelStreams\":1}",
      "expected": "valid"
    }
  ]
}
```

- Every generated file carries `generatedBy` (the generator script) and `protocolRevision` (the PROTOCOL.md section 13 entry it was generated from).
- `schema` is one schema file name. A case may carry its own `schema`, which then wins; `common.json` and `json-rules.json` do so, because their cases run through several message schemas, and those two files carry no file-level `schema`. The member is informative: runners decode by the message's `type`.
- `json` is the exact text, because cases with repeated member names, number forms and escapes cannot be written as parsed JSON. A body that is not valid UTF-8 cannot be a JSON string, so such a case has `bodyHex` (the exact body bytes as lowercase hex) in place of `json`; every case has exactly one of the two.
- `expected` takes these values, by vector set:
  - `controlMessages`: `valid`, `malformedMessage`, `protocolViolation`, `unsupportedMessageType` (PROTOCOL.md 1.3); `handledAsInternalError` for a malformed `error`, which is never answered (6.2 rule 4); `declined` for a clipboard offer that is valid but breaks 7.11 step 3. A `deviceHello` case is decoded as the first record of a session (4.3), so every invalid `deviceHello` case expects `protocolViolation`.
  - `connectionIntent` (`noise/connection-intent.json`): `valid`, or a handshake failure kind of 4.2: `handshakePayloadInvalid` for a payload of 1 to 256 bytes that breaks the JSON rules or the schema, `handshakeMessageLength` for a payload that makes message 3 longer than 320 bytes.
  - `discoveryPayloads`: `valid` or `dropped` (section 3 rule 4).
  - `traceLines`: `valid` or `invalid`.
  - `qrCodes` (`qr/codes.json`): `valid`, `invalidCode` ("not a WDT pairing code"), `newerVersion`, or `addressNotLocal` (4.6, shown as an invalid address).
  - `qrAddresses` (`qr/addresses.json`): `valid` or `addressNotLocal`.
- For a valid case, an optional `decoded` member holds the object after unknown members and unknown or repeated capabilities are dropped; for a valid QR code, the decoded `host`, `port`, `fingerprint`, `token` and `name`.
- `minimumUtf8ByteLength` and `maximumUtf8ByteLength` are custom schema keywords (PROTOCOL.md 1.2) that standard JSON Schema validators ignore. The generator in `tools/vector-generator/` enforces them itself, and it has a test that a string one byte past each such limit is invalid.
- A case that needs context carries it in a `context` member: `offerItemCount` (the offer's `itemCount`) for a manifest batch, `receiverDeviceHello` (the receiver's own `deviceHello` as a parsed object) for a decision, `localSubnet` for a QR code.

## Other vector formats

Every file has `vectorSet`, `generatedBy`, `protocolRevision` and `cases`; each case has a `name`.

- `discovery/datagrams.json`, `vectorSet` `discoveryPayloads`: `datagramHex` (the whole datagram, header included, as lowercase hex) and `expected` (`valid` or `dropped`, PROTOCOL.md section 3 rule 4).
- `trace/sequences.json`, `vectorSet` `traceSequences`: one side's history of one transfer (PROTOCOL.md 7.15 "Runs and crashes"). `runs` is an array with the exact text of each run's trace in run order, every complete line ending with `\n`, so a cut last line shows as text without a final newline. `expected` is `complete`, `unfinished` or `invalid`; a `complete` case adds `outcome`, the event name of the terminal event that decides (the last one).
- `paths/collisions.json`, `vectorSet` `nameCollisions`: `profile`, `existingNames` (names that already exist in the save folder as files or directories), `existingLinks` (names that already exist there as links), `entries` (`entryIndex`, `entryKind`, `relativePath`, in manifest order), and two arrays with one element per entry, in the same order: `expectedSavedRelativePaths` (the saved path, or `null` for an entry that is rejected) and `expectedErrorCodes` (`pathRejected` for a rejected entry, otherwise `null`), PROTOCOL.md 7.8 and 7.9.
- `paths/name-mapping.json`, `vectorSet` `nameMapping`: `profile`, `component` and `expected` (the mapped component, before the collision rule).
- `paths/rules.json`, `vectorSet` `pathRules`: `relativePath` and `expected` (`accepted` or `pathRejected`), and for link cases `existingEntries` (`kind` `directory`, `symbolicLink`, `junction` or `reparsePoint`, and `relativePath`) and `appliesTo` (the platforms that can create them: `linux`, `windows`).
- `resume/states.json`, `vectorSet` `resumeStates`: `transferIdentifier`, `journal` (`manifestEntryCount`; `entries` with `entryIndex`, `outcome` `verified`, `failed` or `null` for none, `restartCount` and `verifiedChunkIndexRanges`; `lostEntryIndexes`, the entries that fail the check of PROTOCOL.md 7.3 step 9) and `expectedPages`, the `resumeState` pages as parsed objects, in order. A vector file is not a control message, so `null` is allowed there.
- `sas/hkdf-rfc5869.json` (`hkdfSha256Rfc5869`) and `sas/codes.json` (`sasCodes`): inputs and outputs as lowercase hex, plus `sasNumber`, `code` and both display forms for a code.

## Cases per schema

Each row names the cases that WP-1.2 writes. Every schema has at least one valid and one invalid case. Common definitions are tested through the messages that use them. "Missing X" means the field is absent; "null X" means it is `null`.

| Schema | Valid cases | Invalid cases |
|---|---|---|
| `control-message.schema.json` | a known type; an unknown type with extra members (`unsupportedMessageType`) | `type` missing; `type` a number; the body a JSON array; nesting of 9 levels (all `protocolViolation`) |
| `common.schema.json` (through `transferContinue`, `deviceHello`, `entryEndBatch`, `discovery-payload`) | UUID version 4 with each variant digit `8`, `9`, `a`, `b`; integer 0; integer 2^53 - 1; fingerprint of 64 lowercase hex | uppercase UUID; UUID version 1; UUID with variant digit `c`; integer 2^53; integer `-1`; `1.0`; `1e3`; uppercase fingerprint; fingerprint of 63 characters; digest with a `g` |
| `connection-intent.schema.json` | `control`; `presence`; `transferData` with stream 1 and with stream 3; a payload of exactly 256 bytes (padded with an unknown member) | `transferData` without `streamIndex`; `streamIndex` 0; `streamIndex` 4; `control` with `transferIdentifier`; unknown purpose; a repeated member (all `handshakePayloadInvalid`); a payload of 257 bytes, which makes message 3 321 bytes (`handshakeMessageLength`, before decryption, 4.2 rule 1) |
| `discovery-payload.schema.json` | `everyone` with name; `trustedOnly` without name; unknown capability (dropped); repeated capability (dropped); name of 64 code points | `trustedOnly` with name; `everyone` without name; name of 65 code points; `tcpPort` 0 and 65,536; 33 capabilities; capability `Transfer`; uppercase fingerprint; `wifiBand` `3GHz` |
| `error.schema.json` | session error; transfer error with `transferIdentifier`; `detail` of 1,024 bytes | unknown `code`; `detail` of 1,025 bytes; empty `detail`; missing `code` (all `handledAsInternalError`) |
| `deviceHello.schema.json` | full; unknown capability (dropped); `applicationVersion` `2.0.0-rc.1+build.5`; 4,096 bytes | `maximumParallelStreams` 0 and 5; `applicationVersion` `02.0.0`; null `capabilities`; missing `platform`; `protocolVersion` 0; 4,097 bytes; a repeated member name; an unknown `type` as the first record (all `protocolViolation`, 4.3) |
| `pairingRequest.schema.json` | without token; with token of 26 characters, ending in each of `A`, `E`, `I`, `M`, `Q`, `U`, `Y`, `4` | lowercase token; token of 25 and 27 characters; token with `1` or `0`; token with a padding bit set (last character `B` and `H`) |
| `pairingConfirmation.schema.json` | true; false | `"true"` as a string; missing `sasConfirmed` |
| `pairingResult.schema.json` | trusted true; false with each `failureReason` | false without `failureReason`; true with `failureReason`; unknown `failureReason` |
| `transferOffer.schema.json` | 2 files; `itemCount` 10,000 with 100 items; folder with `entryCountEstimate`; each `clipboardContentKind`; clipboard offers that break 7.11 step 3 (`declined`, section 11 item 16) | `itemCount` 0 and 10,001; 101 items; 0 items; items count not `min(itemCount, 100)`; `itemIndex` out of position; `displayName` `a/b`, `..`, empty and of 256 bytes; title empty and of 257 bytes; old field `clipboardImage` without `clipboardContentKind`; `sentAtEpochMilliseconds` missing |
| `transferDecision.schema.json` | accepted with 1 stream; accepted with `trustSender` and 4 streams; declined; busy; `insufficientStorage` with both byte fields | `insufficientStorage` without `availableBytes`; accepted with `requiredBytes`; declined with `trustSender` true; `maximumParallelStreams` 5; more streams than the receiver's `deviceHello` (context) |
| `manifestBatch.schema.json` | one file; directory and file; empty last batch; 500 entries (with 1-character paths and small sizes, because ordinary paths reach the byte limit first, PROTOCOL.md section 8); a `relativePath` with `..` (valid message, entry fails with `pathRejected`); two files of 2^53 - 1 bytes (valid message, the transfer fails with `limitExceeded`, section 11 item 23) | empty batch that is not last; 501 entries; non-consecutive indexes; `sizeBytes` `-1` and 2^53; unknown `entryKind`; directory with `sizeBytes` 1; `itemIndex` at `itemCount` (context); `entryIndex` 10,000,000 |
| `chunkAcknowledgementBatch.schema.json` | one range; 32 entries with 32 ranges each; range `[512, 600]` | empty `acknowledgements`; range of three numbers; `first` above `last`; overlapping ranges; touching ranges `[0,1],[2,3]`; 33 entries |
| `chunkRejection.schema.json` | `digestMismatch`; `writeFailed` | unknown reason; `chunkIndex` 2^32 |
| `entryEndBatch.schema.json` | zero-byte file with `chunkCount` 1; 64 entries | `chunkCount` 0; `chunkCount` not matching `sizeBytes`; uppercase digest; 65 entries |
| `entryCompletionBatch.schema.json` | verified; verified with `savedRelativePath`; failed with each entry code | failed without `errorCode`; verified with `errorCode`; failed with `savedRelativePath`; entry code `untrustedPeer`; 65 entries |
| `entryRestart.schema.json` | `sourceChanged` count 1; `entryDigestMismatch` count 3 | count 0 and 4; reason `partialDataLost`; missing `sizeBytes` |
| `entryRestartRequest.schema.json` | count 0; count 3 | missing `restartCount`; count 4; reason `userRequested` |
| `entryUnavailable.schema.json` | each reason | unknown reason; missing `entryIndex` |
| `transferPause.schema.json` | each reason | unknown reason |
| `transferContinue.schema.json` | valid | uppercase `transferIdentifier`; missing `transferIdentifier` |
| `transferResumeRequest.schema.json` | valid | UUID version 1 |
| `resumeState.schema.json` | single page; three pages with `resumeStateComplete` only on the last; a middle page with completed, failed and partial elements; partial entry with restart count and no ranges; unpublished entry with all chunks verified | missing `resumeStateComplete`; missing `manifestEntryCount`; overlapping entry ranges; a partial entry inside a completed range; restart count 4 |
| `transferCancel.schema.json` | each of the five reasons | free-text reason; missing reason |
| `transferCompleted.schema.json` | valid; zero verified entries | `verifiedEntryCount` `2.5`; missing `receivedBytes` |
| `clipboardItem.schema.json` | `text`; `link`; `files` with 1 and 20 items; folder without size | `text` with `fileItemCount`; `files` without `fileItems`; 21 items; `fileItemCount` 0 and 10,001; more items than `fileItemCount`; folder with `sizeBytes`; `displayName` containing `/`; empty `text` |
| `clipboardFilesRequest.schema.json` | valid | missing `transferIdentifier`; uppercase `clipboardItemIdentifier` |
| `presenceStatus.schema.json` | each visibility; with battery 0 and 100 | battery 101; unknown visibility |
| `callStateChanged.schema.json` | ringing with all fields; missed without optional fields; photo of 43,692 characters | name of 257 bytes; photo of 43,693 characters; photo with bad padding; unknown state |
| `callCommand.schema.json` | answer; decline; reply with text of 1,024 bytes | `silenceRinger`; answer with `messageText`; reply without text; reply with text of 1,025 bytes |
| `callCommandResult.schema.json` | each outcome; with `detail` | command `silenceRinger`; unknown outcome |
| `phoneAlertState.schema.json` | empty commands; all three; unknown extra field (ignored) | repeated command; unknown command `replyToMessage` |
| `phoneAlertSubscription.schema.json` | true; false | missing `enabled` |
| `phoneMessage.schema.json` | text of 0 and 16,384 bytes; alphanumeric sender | text of 16,385 bytes; sender empty and of 257 bytes; missing `textTruncated`; `messageIdentifier` not a UUID version 4 |
| `phoneAlertAcknowledgement.schema.json` | valid | identifier `abc` |
| `capabilitiesUpdate.schema.json` | unknown capability (dropped); empty list | 33 capabilities; capability of 65 characters |
| `trace-event.schema.json` | one line per event of PROTOCOL.md 7.15 (29 lines); `transferCancelled` without reason | unknown field; file name field; missing required field of each event kind; `sessionClosed` reason `connectionLost`; `entryEnded` with a `reason`; `sessionClosed` with exception text as `reason`; `manifestBatchSent` with `entryCount` instead of `batchEntryCount`; `entryFailed` with `errorCode` `untrustedPeer`; `failureKind` on `chunkSent`; `errorCode` on `offerSent`; `transferPaused` without `pausedBy`; `implementation` `java` |

## JSON rule cases (section 11 item 18)

In `messages/json-rules.json`, applied to `transferContinue` and `resumeState`, and to `pairingRequest` where the case needs an optional field, which the other two do not have. The lexical pass of PROTOCOL.md 1.3 checks unknown members like known ones, so the cases inside an unknown member fail although both libraries skip such a member unchecked; the quoted integer and boolean cases fail although kotlinx.serialization converts them by default:

| Case | Expected |
|---|---|
| repeated top-level member, same value | `malformedMessage` |
| repeated nested member in `resumeState.partialEntries` | `malformedMessage` |
| top-level unknown members that are equal after unescaping, `{"type":...,"a":1,"\u0061":2}` | `malformedMessage` |
| `type` and `\u0074ype` in one object | `protocolViolation` |
| `null` for an optional field (`pairingRequest.pairingToken`) and for a required field (`transferContinue.transferIdentifier`) | `malformedMessage` |
| integer as `1.0`, `1e3`, `1E3`, `-0`, `-1`, 2^53 | `malformedMessage` |
| integer as `01` (not RFC 8259 syntax) | `protocolViolation` |
| `"1"` for an integer (`resumeState.manifestEntryCount`) | `malformedMessage` |
| `"true"` for a boolean (`resumeState.resumeStateComplete`) | `malformedMessage` |
| `"\ud800"`, `"\udc00"` and `"\ud800\u0041"` in a string | `malformedMessage` |
| raw TAB (byte `09`) inside a string | `protocolViolation` |
| repeated member name inside an unknown member | `malformedMessage` |
| `null` inside an unknown member | `malformedMessage` |
| `"\ud800"` inside an unknown member | `malformedMessage` |
| `1E3` inside an unknown member | `malformedMessage` |
| repeated `type` member | `protocolViolation` |
| repeated member in a message of an unknown `type` | `unsupportedMessageType` |
| nesting of exactly 8 levels | `valid` |
| nesting of 9 levels | `protocolViolation` |
| nesting of 8 levels reached inside an unknown member | `valid`, member dropped |
| nesting of 9 levels reached inside an unknown member | `protocolViolation` |
| invalid UTF-8 byte in the body (`bodyHex`) | `protocolViolation` |
| unknown member at the top level and nested | `valid`, member dropped |

## Count

The table lists 96 valid and 153 invalid items for the 37 schemas, and the JSON rules add 23 cases. Items that say "each" or name two values expand to about 350 message, discovery, intent and trace cases. The other folders come on top. WP-1.2 reports the exact count of each folder in its report.

## QR vector format (section 11 item 29)

`qr/codes.json` has `vectorSet` `qrCodes` and `cases` with `name`, `uri` (the exact text), `expected`, `context` (`localSubnet`) where the host needs it, and `decoded` for a valid code; the scanner checks in the order of PROTOCOL.md 4.5. `qr/addresses.json` has `vectorSet` `qrAddresses` and `cases` with `name`, `address` (dotted IPv4 text), `context` (`localSubnet`, for example `192.168.1.0/24`, which the broadcast case needs) and `expected` (`valid` or `addressNotLocal`); every address case runs both as the `host` of an otherwise valid QR code and as a manual address.

## Scenario format (`scenarios/`)

Session-level behaviour is not a transfer state machine, so its vectors are scripted exchanges with the device under test, run by the interop suite (WP-1.10) against `wdt-cli` and `jvm-peer` in both directions. The harness plays the other devices with the other implementation's protocol code. One file per item, `vectorSet` `scenarios`, with `cases`:

- `name`; `setup`: the device under test's trust store (fingerprints with `pairing` or `incomingOffer`), `visibility`, `pairingScreenOpen`, settings (`automaticAccept`, clipboard sync, "Sync copied files", phone alert switches and subscriptions), and the peers the harness plays, each with a fixed key pair;
- `steps`: an array, each step one of:
  - `peer`: an action of a harness peer: `connect` (with `connectionPurpose` and, for `transferData`, `transferIdentifier` and `streamIndex`), `send` (a control message as exact JSON text), `sendDatagram` (a discovery payload and source address), `ping`, `close`, `wait` (milliseconds);
  - `local`: an action on the device under test through its test interface: `removeTrustedDevice`, `resetIdentity`, `setVisibility`, `openPairingScreen`, `closePairingScreen`, `answerPairing` (`codesMatch` true or false), `decide` (`decisionMade` values), `copyFiles`, `phoneAlert` (a call state or a message), `advanceTestClock` (only where the test clock replaces a period, as in L2);
  - `expect`: what a harness peer observes within `withinMilliseconds`: `message` (a control message, compared as a parsed value, unknown members of the device under test allowed), `error` (`code`, with or without `transferIdentifier`), `sessionClosed` (`byPeer` true or false), `datagram`, `noMessage` (nothing for the whole period), `noDatagram`, `connectionRefused`.
- Periods of section 8 (the 10-second binding deadline, the 10 minutes that a phone keeps an unacknowledged alert, the rate limits per minute) run on real time unless the case sets `testClock` true; implementations then expose a test clock to the harness, never in release builds.
