# WDT wire protocol, version 1

Status: DRAFT. Owner: `wdt-architect`, who finalizes it in WP-1.1 and freezes it at the end of Phase 1. After the freeze, any change needs a new decision entry and updated vectors in the same work package. Revised on 2026-12-14 (FU-16, D-06 rules 1 to 9, D-08): handshake sizes, deadlines and failure handling (4.2), trust checks and `deviceHello` (4.3), listener and visibility (4.6), simultaneous connections (4.7), record layer minimums (5), limits (8), security considerations (10) and the hostile public key vectors (11). D-35 reaches sections 7 and 8 in WP-1.1. Revised on 2026-12-15 (FU-37, D-64, spike S3): stream start and growth (7 item 2, new 7.10), one chunk at a time per stream and a window per stream (7 item 5), acknowledgement batches per stream defined in bytes (6, 7.1), how the entry digest handles chunks out of order (7.2), and the matching rows of section 8. No record layout or message field changed. Revised on 2026-12-21 (D-68, owner answer Q-48): `transferOffer` carries `clipboardContentKind` in place of `clipboardImage` (6), clipboard transfers get their own rules (new 7.11), with two rows in section 8, a line in section 10 and vector item 16. Revised on 2026-12-21 (D-71, owner answers Q-50 and Q-51): a copy of files is announced by a `clipboardItem` with `contentKind` `files` and pulled with the new `clipboardFilesRequest` (6, 7.11). Section 8 gets new `files` limits, the announcement limits and a request timeout, and sections 10 and 11 item 16 follow. Revised on 2026-12-21 (D-73, owner request OR-9): phone alerts from several phones and incoming text messages: call and message identifiers (1), the capability `messageEvents` (3), four messages `phoneAlertState`, `phoneAlertSubscription`, `phoneMessage` and `phoneAlertAcknowledgement` (6), their rules in the new 6.1, three rows in section 8, a line in section 10 and vector item 17. WP-1.1 finalizes them with the rest of the draft. Revised on 2026-12-22 (D-73 status note, owner answer Q-57): a receiver ignores a capability it does not know (1), with vectors in 11 items 4, 5 and 17, and the reply to a text message from the computer is listed as a later extension (12). No message field changed.

Both implementations (Kotlin in `android/core`, Rust in `desktop/crates`) must follow this document exactly. Where it is unclear, ask the architect and fix the document first.

## 1. Conventions

- Integers are unsigned and big-endian unless stated otherwise.
- Control messages are UTF-8 JSON objects with a `type` field. Field names are camelCase and unabbreviated, like the code. Unknown fields are ignored. An unknown `type` is answered with an `error` of code `unsupportedMessageType` and otherwise ignored. A capability string that the receiver does not know is ignored, in discovery datagrams, `deviceHello` and `capabilitiesUpdate` alike, so a later version can add one (section 12).
- Text is NFC-normalized before it is sent. Timestamps are milliseconds since the Unix epoch (`...AtEpochMilliseconds`).
- Identifiers of transfers, clipboard items, calls and messages are lowercase UUID version 4 strings.
- Hex strings are lowercase.

## 2. Identity

- Each installation generates one static X25519 key pair on first start (D-06).
- `deviceFingerprint` = SHA-256 of the 32-byte static public key, as 64 hex characters.
- Display form: the first 8 bytes as uppercase hex pairs joined by colons, prefixed with "SHA-256" in the UI: `4F:A2:91:0C:7E:13:B8:55`.
- "Reset identity" in settings creates a new key pair. All peers then see a new device and must pair again.

## 3. Discovery (UDP)

Group `239.255.47.1`, port `47001`. Fallback: the subnet broadcast address on the same port. Replies are unicast to the sender's address and port.

Datagram layout:

| Offset | Size | Field |
|---|---|---|
| 0 | 4 | Magic `57 44 54 44` ("WDTD") |
| 4 | 1 | Protocol version, `1` |
| 5 | 1 | Datagram kind: `1` announce, `2` query, `3` reply, `4` goodbye |
| 6 | rest | UTF-8 JSON payload, at most 1,200 bytes |

Payload fields:

| Field | Type | Notes |
|---|---|---|
| `deviceFingerprint` | string | Always present |
| `deviceName` | string | Omitted when visibility is `trustedOnly`. At most 64 characters |
| `deviceKind` | string | `phone`, `tablet`, `laptop`, `desktop` |
| `platform` | string | `android`, `windows`, `linux` |
| `operatingSystemVersion` | string | For example `Android 4.4.4`, `Windows 11`, `Debian 13` |
| `applicationVersion` | string | Semantic version |
| `tcpPort` | integer | Session port |
| `visibility` | string | `everyone` or `trustedOnly` (Hidden sends nothing) |
| `networkMedium` | string | `wifi`, `ethernet`, `unknown` |
| `wifiBand` | string | Optional: `2.4GHz`, `5GHz`, `6GHz` |
| `capabilities` | array of string | Subset of `transfer`, `clipboard`, `presence`, `callEvents`, `callAudioHandsFree`, `messageEvents` (the device can forward incoming text messages, 6.1) |
| `announcementSequence` | integer | Increments per datagram |

Timing: announce every 3 seconds for 15 seconds after start or a network change, then every 10 seconds. A user refresh sends a query. A peer is stale after 3 missed intervals and is then removed from the live list. A goodbye removes it at once.

## 4. Session establishment (TCP)

### 4.1 Version preamble (cleartext)

1. The initiator sends 8 bytes: `57 44 54 32` ("WDT2"), the highest supported protocol version (`01`), then 3 zero bytes.
2. The responder answers with 8 bytes: `57 44 54 32`, the selected version, a status byte (`00` ok, `01` version unsupported, `02` busy, `03` refused), then 2 zero bytes.
3. On any status other than `00`, both sides close.
4. The preamble belongs to the handshake phase: its deadlines and its failure handling are those of 4.2.

### 4.2 Noise handshake

Hardened on 2026-12-14 after the security review of spike S1 (D-06 rules 1 to 6). WP-1.1 reviews this section and confirms the numbers marked "proposed".

- Protocol name: `Noise_XX_25519_ChaChaPoly_SHA256`.
- Prologue: ASCII `WDT/2 prologue` followed by the 8 initiator preamble bytes and the 8 responder preamble bytes. This binds the version choice into the handshake.
- Every handshake message is sent as a frame: a 2-byte length, then the message.

| Message | Pattern | Payload | Message length |
|---|---|---|---|
| 1, initiator to responder | `-> e` | empty | exactly 32 bytes |
| 2, responder to initiator | `<- e, ee, s, es` | empty | exactly 96 bytes |
| 3, initiator to responder | `-> s, se` | `connectionIntent` JSON, 1 to 256 bytes | 65 to 320 bytes |

Message 2 is 32 bytes of `e`, 48 bytes of encrypted `s` and the 16-byte tag of the empty payload. Message 3 is 48 bytes of encrypted `s`, then the payload and its 16-byte tag.

`connectionIntent` fields: `connectionPurpose` = `control`, `transferData` or `presence`. With `transferData` it adds `transferIdentifier` and `streamIndex` (1 to 3). It follows the JSON rules of section 1. The responder needs it for the trust check in 4.3. The device details travel later, in `deviceHello` (4.3, section 6).

Rules:

1. Lengths first. Message 1 is exactly 32 bytes: the initiator's `e` and nothing else. A longer message 1 would carry a payload that nothing authenticates yet, so it is rejected. More generally, each side reads the 2-byte frame length and checks it against the table before it reads the body. A wrong length ends the handshake with failure kind `handshakeMessageLength`, without reading or decrypting the body.
2. Deadlines. The handshake phase lasts from the moment the TCP connection is accepted or established until the side has received the other side's `deviceHello` (4.3). It must finish within 10 seconds. Within that phase, each frame (the preamble and each handshake message) must be complete within 5 seconds (proposed) after the side starts waiting for it. A deadline counts complete frames, never bytes: bytes that arrive slowly do not extend it. A missed deadline is failure kind `handshakeDeadline`.
3. Hostile public keys. Inside every Diffie-Hellman operation (ee, es, se), each side checks the remote public key first: a key with bit 255 set, or with a value of p = 2^255 - 19 or more, is failure kind `nonCanonicalKey`. It then checks the result: 32 zero bytes, compared in constant time, are failure kind `lowOrderKey`. Both checks run in the first Diffie-Hellman operation that uses the key, before the result is mixed into the handshake state:
   - a hostile `e` in message 1 fails on the responder at `ee` inside the writing of message 2, before any byte of message 2 is sent;
   - a hostile `e` in message 2 fails on the initiator at `ee` inside the reading of message 2, before the encrypted static key is decrypted;
   - a hostile `s` fails at `es` on the initiator (message 2) or at `se` on the responder (message 3), before that message's payload is decrypted.
   Every case in `vectors/noise/hostile-public-keys.json` must fail with its stated failure kind at its stated step, and the control case must succeed (D-06 rule 1).
4. Payloads. Message 1 and message 2 carry empty payloads; any other payload is `handshakeMessageLength`. A message 3 payload that is not valid `connectionIntent` JSON is failure kind `handshakePayloadInvalid`. A failed decryption is failure kind `handshakeDecryptionFailed`.
5. Any failure ends the connection. Every failure in the preamble or the handshake closes the connection with an abort (CROSS_LANGUAGE_NETWORKING.md section 4), and no `error` message is sent, because no secure channel exists yet. The connection retries nothing, and the handshake state is discarded. An implementation never continues from a state rolled back before the failed message. A new attempt is a new connection, and the limits of section 8 count it.
6. Failure kinds: `preambleInvalid`, `handshakeMessageLength`, `handshakeDeadline`, `nonCanonicalKey`, `lowOrderKey`, `handshakeDecryptionFailed`, `handshakePayloadInvalid` and `remoteKeyMismatch` (4.3). Both implementations use these names in their error types and in the `sessionClosed` trace event, next to the `TransportFailure` value (`protocolViolation`, or `silenceTimeout` for `handshakeDeadline`). The vectors name the expected failure kind.

### 4.3 Trust checks and device details

Two checks run at fixed points of the handshake, and the device details are exchanged only after them.

**Initiator check**, after it has read message 2 and before it writes message 3. It computes the responder's `deviceFingerprint` from the remote static key and compares it with the fingerprint it expects:

- QR pairing: the `fingerprint` of the QR code (4.5);
- a trusted device: the fingerprint in the trust store;
- a device chosen from discovery: the fingerprint of its beacon;
- a manual address without a known fingerprint: no comparison, and only a `control` connection for pairing (SAS) is allowed.

On a mismatch the initiator ends the handshake with failure kind `remoteKeyMismatch` and never sends message 3. The wrong device therefore never learns the initiator's static key or intent.

**Responder check**, after it has read message 3 and before it sends or accepts any application record. It computes the initiator's `deviceFingerprint` and applies this table to the `connectionPurpose` of `connectionIntent`:

| Remote device | `control` | `transferData` | `presence` |
|---|---|---|---|
| Trusted | allowed | allowed for a known transfer | allowed |
| Unknown, local visibility `everyone` or a pairing screen open | allowed, user confirmation needed (SAS) | refused | refused |
| Unknown, other cases | refused | refused | refused |

Refusal: send `error` with code `untrustedPeer` as the only record, then close.

**Device details.** After its own check has passed, each side sends `deviceHello` (section 6) as its first record: the initiator right after message 3, the responder right after its check. The first record that a side receives must be `deviceHello`, or `error` from the responder. Anything else is `protocolViolation`. No other record is sent or processed before the peer's `deviceHello` has arrived.

### 4.4 Short authentication string (SAS)

```
sasBytes  = HKDF-SHA256(inputKeyMaterial = handshakeHash, salt = 32 zero bytes, info = "WDT SAS v1", length = 8)
sasNumber = (first 4 bytes of sasBytes as unsigned 32-bit big-endian) mod 1,000,000
display   = sasNumber as 6 digits with leading zeros, shown as "482 913" or "482-913"
```

`handshakeHash` is the Noise handshake hash after message 3. Both sides compute the same value unless someone is in the middle.

### 4.5 QR pairing payload

`wdt://pair?version=1&host=<ip>&port=<port>&fingerprint=<64 hex>&token=<base32, 16 random bytes>&name=<url-encoded name>`

The token is valid for 120 seconds and only once. The scanning device connects and checks that the responder fingerprint equals `fingerprint` before it sends handshake message 3 (4.3). After the `deviceHello` exchange it sends `pairingRequest` with the token. The showing device compares the token in constant time (D-06 rule 7). A wrong token ends the attempt with `pairingRejected` and does not use up the valid token. Both directions are now authenticated, so no SAS comparison is needed. Without a QR code, both devices show the SAS and both users confirm it.

### 4.6 Listener and visibility

| Local visibility | TCP listener |
|---|---|
| `everyone` | open |
| `trustedOnly` | open |
| Hidden | closed; open only while the pairing screen ("Show code") is open |

- An untrusted device that connects to an open listener learns only the fingerprint (from message 2), which the beacons already show. Message 2 carries no payload, and `deviceHello` follows only after the trust check (4.3).
- Outgoing connections work in every mode. Sessions that are open when the device becomes hidden stay until they end. Connections to a hidden device fail, so the sender of an incoming transfer waits (7.3) until the device becomes visible again.
- Every accepted connection first passes the limits of section 8: new connections per source address, pending handshakes and sessions from unknown devices. A connection over a limit is closed at once with an abort, before the preamble is read, and the initiator treats that as a transient failure with the backoff of 7.3.

### 4.7 Simultaneous connections

Two sessions between the same two devices are duplicates when they have the same `connectionPurpose` and one of these holds:

- both are `presence` sessions;
- both are `control` sessions without a transfer yet (pairing or a first offer);
- both belong to the same transfer: `control` sessions of that transfer, or `transferData` sessions with the same `streamIndex`.

The rule, applied by each side when the `deviceHello` exchange of the newer session completes:

1. Same initiator: the newest session wins, and the older one is closed (7.3 step 7).
2. Different initiators, because both devices connected to each other at the same moment: the session whose initiator has the smaller `deviceFingerprint` survives. Fingerprints are compared as 32 bytes, unsigned, from the first byte. The other session is closed gracefully with `error` code `duplicateSession`. Both sides compute the same answer, so exactly one session survives.
3. A request that was waiting on the closed session (a `transferOffer`, a `pairingRequest` or a `clipboardFilesRequest`) is sent again on the surviving session. Offers are idempotent by `transferIdentifier` (7.5), and so are clipboard file requests (7.11 step 2). A repeated `pairingRequest` within one pairing attempt is ignored.

Sessions count toward "Concurrent sessions per peer" (section 8) only after these rules have run, so duplicates cannot fill the limit. A new session beyond the limit is refused with `error` code `limitExceeded`.

## 5. Record layer

After the handshake, every Noise transport message is sent as a 2-byte length followed by the ciphertext, 17 to 65,535 bytes: at least the record type byte plus the 16-byte tag. The plaintext (1 to 65,519 bytes) is one record:

| Record type (byte 0) | Name | Body |
|---|---|---|
| `0x01` | ControlMessage | UTF-8 JSON, at most 65,518 bytes |
| `0x02` | DataSegment | `entryIndex` u32, `chunkIndex` u32, `segmentOffset` u32 (offset inside the chunk), then up to 65,506 payload bytes |
| `0x03` | ChunkEnd | `entryIndex` u32, `chunkIndex` u32, `chunkLength` u32, `blake3Digest` 32 bytes |
| `0x04` | Ping | empty |
| `0x05` | Pong | empty |

Keepalive: each side sends Ping when it has sent nothing for the Ping interval in section 8, and answers Ping with Pong. A session that receives no complete record for the silence timeout in section 8 is dead (7.4). Bytes of an incomplete frame do not count.

The sender checks the plaintext limit of 65,519 bytes before it encrypts, so an oversized record never uses a nonce; handshake payload limits (4.2) are checked the same way. A frame shorter than 17 bytes, a frame that fails to decrypt, an unknown record type, or a record body that breaks its layout ends the session with `protocolViolation`: the connection closes with an abort, and nothing is retried on it (4.2 rule 5).

## 6. Control messages

| `type` | Direction | Fields |
|---|---|---|
| `error` | either | `code`, `detail` (optional, for logs only) |
| `deviceHello` | either, the first record of each side (4.3) | `deviceName`, `deviceKind`, `platform`, `operatingSystemVersion`, `applicationVersion`, `protocolVersion`, `capabilities`, `maximumParallelStreams` (1 to 4). At most 4,096 bytes |
| `pairingRequest` | the device that started pairing | `pairingToken` (optional, present for QR pairing) |
| `pairingConfirmation` | either | `sasConfirmed` (boolean) |
| `pairingResult` | either | `trusted` (boolean) |
| `transferOffer` | sender to receiver | `transferIdentifier`, `title`, `items` (array of `itemIndex`, `displayName`, `itemKind` = `file` or `folder`, optional `sizeBytes`, optional `entryCountEstimate`), optional `totalBytesEstimate`, optional `totalEntryCountEstimate`, `manifestStreaming` (boolean), `clipboardContentKind` = `none`, `image` or `files` (7.11), `sentAtEpochMilliseconds` |
| `transferDecision` | receiver to sender | `transferIdentifier`, `decision` = `accepted`, `declined`, `busy` or `insufficientStorage`, `trustSender` (boolean), `maximumParallelStreams` (1 to 4), optional `requiredBytes` and `availableBytes` (with `insufficientStorage`) |
| `manifestBatch` | sender to receiver | `transferIdentifier`, `entries` (array of `entryIndex`, `itemIndex`, `relativePath`, `entryKind` = `file` or `directory`, `sizeBytes`, `modifiedAtEpochMilliseconds`), `manifestComplete` (boolean). At most 500 entries per batch |
| `chunkAcknowledgementBatch` | receiver to sender | `transferIdentifier`, `acknowledgements` (array of `entryIndex`, `chunkIndexRanges` as `[first, last]` pairs). Sent when a stream's acknowledgement batch closes (7.1), on the session of that stream, and names only chunks that stream carried |
| `chunkRejection` | receiver to sender | `transferIdentifier`, `entryIndex`, `chunkIndex`, `reason` = `digestMismatch` or `writeFailed`. Sent on the session of the stream that carried the chunk. The sender sends the chunk again |
| `entryEndBatch` | sender to receiver | `transferIdentifier`, `entries` (array of `entryIndex`, `sizeBytes`, `chunkCount`, `entryDigest`). See 7.2 |
| `entryCompletionBatch` | receiver to sender | `transferIdentifier`, `entries` (array of `entryIndex`, `outcome` = `verified` or `failed`, optional `errorCode`, optional `savedRelativePath` when mapping or a collision changed the name) |
| `entryRestart` | either | `transferIdentifier`, `entryIndex`, `reason` = `sourceChanged`, `entryDigestMismatch` or `partialDataLost`, optional `sizeBytes` and `modifiedAtEpochMilliseconds` (from the sender with `sourceChanged`). Both sides discard the entry's progress, and the sender starts it again from chunk 0 |
| `entryUnavailable` | sender to receiver | `transferIdentifier`, `entryIndex`, `reason` = `sourceDeleted`, `sourceUnreadable` or `sourceChanged`. The receiver deletes the entry's partial data and records it as failed |
| `transferPause` | either | `transferIdentifier`, `reason` = `userRequested`, `insufficientStorage` or `storageUnavailable` |
| `transferResumeRequest` | sender to receiver | `transferIdentifier` |
| `resumeState` | receiver to sender | `transferIdentifier`, `completedEntryIndexRanges`, `failedEntryIndexRanges`, `partialEntries` (array of `entryIndex`, `verifiedChunkIndexRanges`) |
| `transferCancel` | either | `transferIdentifier`, `reason` |
| `transferCompleted` | receiver to sender | `transferIdentifier`, `verifiedEntryCount`, `failedEntryCount`, `receivedBytes` |
| `clipboardItem` | either | `clipboardItemIdentifier`, `contentKind` = `text`, `link` or `files`, `createdAtEpochMilliseconds`, `sourceDeviceName`. With `text` and `link`: `text`. With `files`: `fileItemCount` (1 to 10,000, the top-level items of the copy) and `fileItems` (1 to 20 entries and at most `fileItemCount`, each `displayName`, `itemKind` = `file` or `folder`, optional `sizeBytes` for a file). A `displayName` that is not a valid path component (7.8) makes the message malformed. Images travel as clipboard transfers, and the files of a `files` item only on request (7.11) |
| `clipboardFilesRequest` | receiver of a `files` clipboard item to its source | `clipboardItemIdentifier`, `transferIdentifier` (new for each request). Answered by a `transferOffer` or a `transferCancel` with that `transferIdentifier` (7.11 step 2) |
| `presenceStatus` | either | `visibility`, optional `batteryPercent`, optional `charging` |
| `callStateChanged` | phone to computer | `callIdentifier`, `callState` = `ringing`, `active`, `held`, `ended` or `missed`, optional `phoneNumber`, optional `contactDisplayName`, optional `contactPhotoJpegBase64` (at most 32 KiB), `startedAtEpochMilliseconds` |
| `callCommand` | computer to phone | `callIdentifier`, `command` = `answer`, `decline`, `silenceRinger` or `replyWithMessage`, optional `messageText` |
| `callCommandResult` | phone to computer | `callIdentifier`, `command`, `outcome` = `done`, `unsupported` or `failed`, optional `detail` |
| `phoneAlertState` | phone to computer | `callEventsShared` (boolean), `messageEventsShared` (boolean), `callCommandsAllowed` (array of distinct values from `answer`, `decline` and `replyWithMessage`, empty when none). See 6.1 |
| `phoneAlertSubscription` | computer to phone | `enabled` (boolean). See 6.1 |
| `phoneMessage` | phone to computer | `messageIdentifier`, `senderAddress` (the originating address as the network delivered it: a phone number or an alphanumeric sender name), optional `contactDisplayName`, `messageText`, `textTruncated` (boolean), `receivedAtEpochMilliseconds` (the phone's clock when the message arrived). See 6.1 |
| `phoneAlertAcknowledgement` | computer to phone | `alertIdentifier`: the `messageIdentifier` of a `phoneMessage`, or the `callIdentifier` of a `callStateChanged` with `callState` `missed`. See 6.1 |
| `capabilitiesUpdate` | either | `capabilities` |

### 6.1 Phone alerts

A phone alert is an incoming call or an incoming text message that a phone shows on a trusted computer (D-14, D-73). Here "phone" is the device that announces `callEvents` or `messageEvents`, and "computer" is the device that shows its alerts (the desktop app in v2.0; the Android app shows none). Phone alert messages travel only on `presence` sessions, which exist only between trusted devices (4.3).

1. After the `deviceHello` exchange of a presence session, the phone sends `phoneAlertState`, and again whenever one of its fields changes: a switch for this computer, a permission, or what its API level supports. `callCommandsAllowed` lists the commands it would carry out for this computer now.
2. A computer that shows phone alerts sends `phoneAlertSubscription` after the `deviceHello` exchange to a peer that announces `callEvents` or `messageEvents`, and again whenever its "Phone alerts" setting for that peer changes.
3. The phone sends `callStateChanged` and `phoneMessage` on a session only while the latest `phoneAlertSubscription` received on that session has `enabled` true, and only the kinds that its latest `phoneAlertState` shares. Before the first subscription arrives, it sends neither.
4. A `callCommand` whose command is not in `callCommandsAllowed` is answered with `callCommandResult` `outcome` `unsupported`, and nothing happens on the phone.
5. Identifiers: `callIdentifier` is new for each call and the same in every state of that call; `messageIdentifier` is new for each message. A computer keys calls and messages by the phone's `deviceFingerprint` and the identifier.
6. Acknowledged alerts: a `phoneMessage`, and a `callStateChanged` with `callState` `missed`.
   - The computer answers each with `phoneAlertAcknowledgement` once it has recorded the alert, also when it already held that identifier, in which case it records nothing new.
   - The phone keeps each such alert in memory per computer until it is acknowledged: from the moment the alert happens, when its switch for that kind is on and the last subscription received from that computer was enabled, at most 50 alerts per computer (the oldest is dropped first) and at most 10 minutes each (section 8). The queue is lost when the phone's receiver service stops; it is never written to storage. Turning the switch off, or receiving `enabled` false, drops that computer's queued alerts of the affected kinds.
   - On each new presence session, after `phoneAlertState` and once an enabled subscription has arrived, the phone sends the kept alerts in the order they happened, then live ones.
   - Ringing, active, held and ended states are sent live only, never again.
7. A `phoneMessage` that breaks a limit of section 8 is malformed (`malformedMessage`), and the computer does not acknowledge it.

## 7. Transfer semantics

1. The sender opens a `control` session and sends `transferOffer`. The receiver answers `transferDecision`. Trusted senders can be accepted automatically when the receiver's setting allows it. When the known total size does not fit (7.6), the decision is `insufficientStorage`. Clipboard transfers are decided by 7.11.
2. The agreed maximum is `min(own maximum, decision maximum)` streams. The control session carries data as stream 0, and every further stream is a `transferData` session with `streamIndex` 1 to 3. The sender starts with two streams, or one when the agreed maximum is 1, and adds more only by the growth rule of 7.10. The receiver accepts any number of streams up to the agreed maximum and does not take part in the rule.
3. The sender walks the selected items and sends `manifestBatch` messages while it walks. Sending of chunks starts before the walk is finished. `manifestComplete: true` marks the last batch.
4. Files are split into chunks of 8,388,608 bytes. The last chunk may be shorter. A zero-byte file has one chunk of length 0 whose digest is BLAKE3 of empty input. Offsets are 64-bit: `chunkIndex * 8388608` no longer fits in 32 bits from chunk index 512.
5. All segments of a chunk and its ChunkEnd travel on the same stream, in order. A stream carries one chunk at a time: the chunk's DataSegments, the first with `segmentOffset` 0 and each next one starting where the previous one ended, then its ChunkEnd with `chunkLength` equal to the bytes sent, before the first DataSegment of the next chunk. Control records may come in between. A receiver that sees anything else on a stream ends the session with `protocolViolation`. The sender spreads chunks over streams and sends small files back to back without waiting. It starts a chunk on a stream only while that stream's unacknowledged data, plus the new chunk, stays within the window of section 8 (32 MiB and 64 chunks). A chunk counts as unacknowledged from its first DataSegment until an acknowledgement names it. With four streams, at most 128 MiB of a transfer is unacknowledged.
6. The receiver hashes segments as they arrive and writes them at offset `chunkIndex * 8388608 + segmentOffset` into the entry's `.wdtpart` file. At ChunkEnd it checks the BLAKE3 digest, and it acknowledges verified chunks as 7.1 requires.
7. After the last chunk of a file, the sender reports the entry digest in `entryEndBatch`. The receiver publishes the file under its final name only as 7.2 allows.
8. Directory entries are created when their manifest entry arrives and count as verified once created.
9. When the manifest is complete and every entry has an outcome in `entryCompletionBatch`, the receiver sends `transferCompleted`. The sender's transfer ends when that message arrives.
10. Pause and resume: either side sends `transferPause`. To continue, also after a disconnect or a restart of either side, the sender reconnects and sends `transferResumeRequest`. The receiver answers `resumeState` from its journal, and the sender skips what is verified (7.3).
11. Cancel: either side sends `transferCancel`. The receiver deletes the `.wdtpart` files of that transfer and remembers the cancellation for the retention period, so a late resume request gets `error` with code `cancelled`.

### 7.1 Durability and acknowledgement

Before a chunk appears in `chunkAcknowledgementBatch`, the receiver has:

1. written all bytes of the chunk to the `.wdtpart` file,
2. flushed that file to stable storage (`fsync`, `FileChannel.force`, `FileDescriptor.sync` or `FlushFileBuffers`),
3. committed a journal transaction that marks the chunk verified, with its digest.

Steps 2 and 3 cover all chunks of one acknowledgement batch at once. The journal is SQLite in WAL mode with `synchronous=FULL`, so a committed transaction survives a power loss. A chunk that was not acknowledged may be lost in a crash; the sender sends it again.

Acknowledgement batches (D-64):

1. The receiver keeps one open batch per stream: the chunks verified on that stream and not yet acknowledged. A chunk that 7.5 step 2 acknowledges again joins the batch of the stream that carried it.
2. The batch closes at the first of these: it holds at least 16 MiB (16,777,216 bytes) of chunk data, it holds 32 chunks, 250 ms have passed since its first chunk was verified, or the stream ends or fails. A pause or cancel of the transfer closes the batches of all its streams.
3. Closing a batch: flush each `.wdtpart` file that received data in the batch, once; commit one journal transaction for all chunks of the batch; then send one `chunkAcknowledgementBatch` with them on the session of that stream. When that session has already failed, the batch is still flushed and committed. Its chunks are then acknowledged when the sender sends them again on another stream (7.4 step 5, 7.5 step 2), or reported in `resumeState` (7.3).
4. A receiver crash therefore loses at most the open batches: 16 MiB per stream, 64 MiB with four streams. Data re-sent after any fault is at most the sender's windows (7 item 5): 32 MiB per stream, 128 MiB with four streams.

The sender keeps its own journal: the manifest with the identity of each source (path or content URI, size, modification time) and the acknowledged chunks. It is enough to resume after the sender restarts.

### 7.2 Entry completion

1. `entryDigest` is BLAKE3 of the concatenation of the entry's 32-byte chunk digests in chunk index order. Chunks of one entry may travel on different streams and finish out of order, so neither side hashes the file as one sequence. Each side keeps the chunk digests by chunk index: the sender those of the chunks it sent, the receiver those in its journal. Each side computes the entry digest from them when the entry's last chunk is done. No file data is buffered for reordering.
2. The receiver publishes a file only when every chunk is verified, the chunk count and size match `entryEndBatch`, and the two entry digests are equal.
3. Publishing: flush the file; reserve the final name with an exclusive create; move the `.wdtpart` file onto the reservation (rename on file systems, `IS_PENDING` set to 0 on Android MediaStore, `renameDocument` with the Storage Access Framework); flush the directory where the platform supports it; set the modification time (a failure here is not an error); commit the journal; then report `verified` in `entryCompletionBatch`.
4. When the entry digests differ, the receiver sends `entryRestart` with `entryDigestMismatch`. A second mismatch for the same entry makes it `failed` with that code.

### 7.3 Reconnect and resume

1. The sender owns reconnection. It reconnects after a session error, a timeout from 7.4, a network change notice, or a wake from sleep.
2. Backoff: 1 second, doubling up to 30 seconds, with ±20% random jitter. It resets after a session has stayed up for 60 seconds. A network change notice triggers an attempt at once.
3. Address order: the address that last worked, then the addresses discovery currently reports for the receiver's fingerprint, then a manual address.
4. After 30 minutes of timed attempts, the transfer waits for the device. It tries again as soon as discovery sees the receiver or the user asks.
5. The receiver keeps the journal and the `.wdtpart` files of an unfinished transfer for the retention period in section 8. Then it deletes them, and a later `transferResumeRequest` gets `error` with code `transferExpired`.
6. `resumeState` is authoritative. Before answering, the receiver checks each partial entry: the `.wdtpart` file exists and is long enough, and its last verified chunk still has the recorded digest. An entry that fails this check gets `entryRestart` with `partialDataLost`.
7. Newest wins: when a resume request or a `transferData` session arrives for a transfer that still has sessions from the same peer, the receiver closes those older sessions first. The limits in section 8 count only the sessions that remain.

### 7.4 Dead sessions and streams

1. Ping intervals and silence timeouts are in section 8. Any record, including Ping and Pong, counts as a sign of life.
2. A write that has not completed after the write stall timeout means the session is dead.
3. TCP keepalive is enabled on every socket. The application Ping is authoritative.
4. A network change notice (Android `NetworkCallback`, Linux netlink, Windows `NotifyIpInterfaceChange`) closes sessions on the lost network at once.
5. Losing a data stream never fails the transfer. Its unacknowledged chunks move to other streams, and the stream reopens with the backoff from 7.3. A data stream without progress for the stall time in section 8, while other streams progress, is closed and reopened.
6. Losing the control stream closes the data streams of that transfer. The sender reconnects and resumes.

### 7.5 Idempotency

1. A `transferOffer` with a known `transferIdentifier` gets the stored decision. The user is never asked twice.
2. A chunk that is already verified with the same digest is acknowledged again and not written. With a different digest, the receiver treats the source as changed and sends `entryRestart` with `sourceChanged`.
3. Acknowledgement batches are sets of ranges. Repeated or reordered batches change nothing.
4. `entryEndBatch`, `entryCompletionBatch` and `transferCompleted` may arrive more than once. Repeats change nothing.

### 7.6 Storage problems on the receiver

1. Before accepting: when `totalBytesEstimate` is known and free space is below it plus the reserve in section 8, the decision is `insufficientStorage`.
2. At the start of each file entry, the receiver pre-allocates the `.wdtpart` file to `sizeBytes` where the platform allows it: `posix_fallocate` on Linux and on Android API 21+, `SetEndOfFile` on Windows, `RandomAccessFile.setLength` on Android API 19 and 20. A file size limit error (`EFBIG`, for example on FAT32) fails that entry with `fileTooLargeForDestination`. A space error pauses the transfer.
3. A space error at any time (`ENOSPC`, `EDQUOT`, `ERROR_DISK_FULL`) pauses the transfer with `transferPause` reason `insufficientStorage`. The receiver checks free space at the interval in section 8 and resumes on its own when the remaining bytes plus the reserve fit.
4. Lost storage (removed card, unmounted volume, read-only file system, I/O errors, a deleted save folder that cannot be recreated, revoked access) pauses the transfer with reason `storageUnavailable`. When the storage returns, partial entries are checked as in 7.3 step 6.
5. A destination that supports only sequential writes receives into app-private staging, and the file is copied there at entry completion. Free-space checks then cover both places.

### 7.7 Source problems on the sender

1. When listing an entry, the sender records its size, modification time and, where the platform has one, its file identity.
2. Before reading each chunk and after reading the last one, the sender compares these with the open file. A change sends `entryRestart` with `sourceChanged` and the new `sizeBytes` and `modifiedAtEpochMilliseconds`. After three restarts the entry gets `entryUnavailable` with `sourceChanged`.
3. Read errors are retried three times within 10 seconds. Then the entry gets `entryUnavailable` with `sourceUnreadable`, or `sourceDeleted` when the file is gone.
4. When walking folders, the sender never follows links to directories and never opens FIFOs, sockets or device files. It shows skipped items to its user. A link the user selected directly is resolved once.
5. File names that are not valid UTF-8 (possible on Linux) are sent with each invalid byte replaced by U+FFFD, plus `~` and the first 8 hex characters of BLAKE3 of the original name bytes before the extension.

### 7.8 Path validation (security)

These rules protect the receiver. A violation rejects the entry with `pathRejected` and is logged as hostile input.

- Forward slashes separate components. Each component is 1 to 255 bytes of UTF-8. The whole path is at most 4,096 bytes and at most 128 components deep.
- Reject empty components, `.` and `..`, a leading slash, and NUL.
- The receiver maps the name (7.9), resolves the final path inside the chosen save folder, verifies that the result is still inside it, and never follows symbolic links, junctions or other reparse points.

### 7.9 Receiver name mapping

A valid name on one system can be invalid on another. The receiver maps each component for its destination before joining the path, records the mapping in the journal, and shows the original and the saved name in the transfer details. Mapping is deterministic.

| Destination profile | Applies to | Rules |
|---|---|---|
| `posix` | Linux file systems other than FAT, exFAT and NTFS | Replace control characters U+0001 to U+001F and U+007F with `_` |
| `windowsCompatible` | Windows; Android shared and removable storage; FAT, exFAT and NTFS volumes on Linux | The `posix` rule. Replace `<`, `>`, `:`, `"`, backslash, the vertical bar, `?` and `*` with `_`. Replace a trailing dot or space with `_`. Add `_` after the stem of reserved names (`CON`, `PRN`, `AUX`, `NUL`, `COM1` to `COM9`, `LPT1` to `LPT9`, any case, with any extension), so `CON.txt` becomes `CON_.txt`. Compare names case-insensitively for collisions |

- A component longer than the destination allows (255 bytes of UTF-8 on Linux and Android, 255 UTF-16 code units on Windows) keeps an extension of up to 16 characters, shortens the stem at a code point boundary, and gets `~` plus the first 8 hex characters of BLAKE3 of the original component.
- On Windows the receiver uses extended-length paths internally. The transfer details warn about final paths longer than 259 characters, because some programs cannot open them.
- Collisions after mapping get ` (1)`, ` (2)` and so on before the extension. An existing file is never replaced.

### 7.10 Stream count

Only the sender decides how many streams carry a transfer. The count runs from two, or the agreed maximum when that is lower, up to the agreed maximum (7 item 2). The transfer state machine applies this rule on the monotonic clock (D-64):

1. Measuring windows last 4 seconds (section 8). A window counts only if all of these hold for its whole length: the sender had a chunk ready that no stream had started, no stream was opened, closed or lost, and the transfer was neither paused nor reconnecting. A window that does not count is discarded, and the next one starts.
2. The rate of a window is the number of DataSegment payload bytes written to the sockets of all streams during the window, divided by its length.
3. After every change of the stream count, the start included, the first counted window only lets the streams settle. The second counted window gives the rate of that count.
4. When the rate R of the current count is known and the count is below the agreed maximum, the sender opens one more stream. If the rate of the new count is at least 1.15 times R, the stream stays and this step repeats. Otherwise, the sender gives the newest stream no new chunks, closes it gracefully after its last acknowledgement, and opens no more streams. The receiver treats that close as the normal end of the stream (7.1).
5. A reconnect of the control session (7.3) starts the rule again from two streams. When a lost data stream reopens (7.4 step 5), the rule does not restart; only the current window is discarded.

### 7.11 Clipboard transfers

A transfer whose `clipboardContentKind` is `image` or `files` carries clipboard content (D-15, D-68, D-71). Sections 7 to 7.10 apply, with these rules. A transfer with `none` is an ordinary transfer.

1. Start. An `image` transfer is pushed: the device where the image was copied sends it to each device that gets its text items, with the clipboard item identifier as `transferIdentifier`. A `files` transfer is pulled: the device where the files were copied (the source) only sends a `clipboardItem` with `contentKind` `files`. It starts the transfer when a device that received that item (the requester) asks for it with `clipboardFilesRequest`, and uses the request's `transferIdentifier`. The requester chooses a new `transferIdentifier` for each request.
2. Request. The requester sends `clipboardFilesRequest` on the session that carries its clipboard items with the source (the presence session, ARCHITECTURE.md section 4), or on a `control` session that it opens when no session is open. The source runs these checks in order. At the first that fails, it sends `transferCancel` with the request's `transferIdentifier` and the reason given, on the session that carried the request:
   1. the requester is trusted, the source would send it a text clipboard item now, and `clipboardItemIdentifier` names a file copy made on the source that is still in its clipboard history; otherwise `clipboardItemUnavailable`;
   2. the source's clipboard sync and its setting "Sync copied files" are on; otherwise `clipboardSyncDisabled`;
   3. every top-level location of the copy can still be sent (D-67 point 4); otherwise `clipboardItemUnavailable`;
   4. the walk (7.7 item 4) ends within the `files` limits of section 8, with every size known; otherwise `limitExceeded`.

   When all checks pass, the source opens its own `control` session to the requester and sends `transferOffer` (7 item 1). Items that the walk skips (7.7 item 4) are left out, and the source's user is not told. Before it serves a request, the source cancels its unfinished `files` transfer to the same requester, if there is one, with reason `superseded`. A repeated request with the `transferIdentifier` of a transfer that the source already serves changes nothing. A `transferCancel` whose `transferIdentifier` names a pending request, not a transfer, ends that request.
3. Offer: `manifestStreaming` is false, and `totalBytesEstimate` and `totalEntryCountEstimate` are present and exact. The totals are within section 8. An `image` offer has one item of kind `file`.
4. Decision: the receiver answers without asking its user and never shows an incoming request.
   - `image`: `accepted` only when the sender is trusted, the receiver's clipboard sync is on, and the offer meets step 3.
   - `files`: `accepted` only when the offer meets step 3 and its `transferIdentifier` names a request with three properties: this receiver sent it to the sender's fingerprint, less than the request timeout of section 8 ago, and its user has not cancelled it. A `files` offer that answers no such request is declined.
   - Both kinds: `insufficientStorage` when the totals do not fit (7.6), and `declined` in every other case. The sender of an `image` treats `declined` and `insufficientStorage` as not delivered and shows no error. For `files`, the requester shows the outcome on its history entry.
5. Destination: the receiver's clipboard cache (D-68), never the save folder. 7.8 and 7.9 apply with the cache folder as the save folder.
6. Enforcement: when the manifest or the received data passes the offered totals or a limit of section 8, the receiver sends `transferCancel` with reason `limitExceeded` and deletes the transfer's data.
7. All or nothing: the receiver uses the content only after `transferCompleted` with `failedEntryCount` 0, and an `image` only when the file decodes as PNG or JPEG. It writes an `image` to its clipboard. For `files` it runs the action its user chose (D-71 point 4). Otherwise it deletes the transfer's data.
8. Newest wins: when the sender of an `image` has a newer clipboard item for the same receiver, it sends `transferCancel` with reason `superseded` for every unfinished `image` transfer to that receiver. A newer clipboard item never cancels a `files` transfer; step 2 allows one per requester.
9. Restarts: a clipboard transfer resumes after a network loss (7.3), but not after a restart of either side. A sender that restarts sends `transferCancel` with reason `superseded` when it reaches the receiver again. A receiver that restarts deletes the data of its unfinished clipboard transfers and forgets its pending requests. It answers a later `transferResumeRequest` for such a transfer with `error` code `transferExpired`. The requester may send a new request.
10. Identifiers: for an `image`, the `transferIdentifier` is also the clipboard item identifier in both histories. A `files` transfer is linked to its clipboard item by the request.

`superseded`, `limitExceeded`, `clipboardItemUnavailable` and `clipboardSyncDisabled` are values of the `transferCancel` reason; WP-1.1 lists every reason value.

## 8. Limits and timeouts

| Item | Limit |
|---|---|
| Control JSON | 65,518 bytes, nesting depth 8 |
| Top-level items per offer | 10,000 |
| Entries per transfer | 10,000,000 |
| Parallel streams per transfer | 4 including the control stream; the sender starts with 2 (7.10) |
| Stream growth (7.10) | 4-second measuring windows; a new stream stays when the rate rises by at least 15% (both proposed, experiment E2) |
| Acknowledgement batch (7.1) | One per stream; it closes at 16 MiB of chunk data (proposed, experiment E3), at 32 chunks, or 250 ms after its first verified chunk |
| Unacknowledged data per stream (7 item 5) | 32 MiB and 64 chunks, twice the batch |
| Concurrent sessions per peer | 8, counted after the duplicate rules of 4.7 |
| Offers from unknown devices | 3 per minute per fingerprint, 10 per minute in total |
| Handshake phase | 10 seconds from the TCP connection until the peer's `deviceHello` (4.2) |
| Handshake frame | 5 seconds for each complete preamble or handshake frame (proposed) |
| Handshake message lengths | Message 1 exactly 32 bytes, message 2 exactly 96 bytes, message 3 65 to 320 bytes; `connectionIntent` 1 to 256 bytes |
| Transport frame | 17 to 65,535 bytes |
| `deviceHello` | 4,096 bytes |
| New connections per source address | 10 in any 10 seconds (proposed); more are closed at once (4.6) |
| Pending handshakes | 4 per source address, 16 in total (proposed); more are closed at once |
| Sessions from unknown devices | 1 per fingerprint, 4 in total (proposed) |
| Ping interval | 15 seconds without sending during a transfer, 30 seconds on idle sessions |
| Silence timeout | 60 seconds without a complete received record during a transfer, 120 seconds on idle sessions; partial frames do not count |
| Write stall | 60 seconds |
| Data stream without progress | 30 seconds while other streams of the transfer progress |
| Connect attempt | 5 seconds |
| Reconnect backoff | 1 second doubling to 30 seconds, ±20% jitter, reset after 60 seconds connected |
| Timed reconnect window | 30 minutes, then wait for discovery or the user |
| Resume retention on the receiver | 24 hours after the last activity, configurable from 1 hour to 7 days |
| Chunk digest failures | 3 per chunk, then the entry fails |
| Entry restarts | 3 per entry |
| Source read retries | 3 within 10 seconds |
| Free-space reserve | 128 MiB beyond the bytes still expected |
| Free-space check while paused | every 10 seconds |
| Final move retries on Windows | up to 15 seconds with backoff |
| `entryEndBatch` and `entryCompletionBatch` | every 250 ms or every 64 entries |
| Path depth | 128 components |
| Clipboard transfer with `clipboardContentKind` `image` (7.11) | One file item and one entry, at most 16 MiB (16,777,216 bytes) |
| Clipboard transfer with `clipboardContentKind` `files` (7.11) | At most 1 GiB (1,073,741,824 bytes) of file data and 10,000 entries, files and directories together (proposed, D-71 point 5) |
| `clipboardItem` with `contentKind` `files` (6) | `fileItemCount` 1 to 10,000; `fileItems` 1 to 20 |
| Clipboard file request (7.11) | The matching `transferOffer` arrives within 30 seconds of `clipboardFilesRequest` (proposed); later offers are declined |
| Pairing token | 120 seconds, single use |
| Contact photo in call events | 32 KiB |
| `phoneMessage` (6.1) | `messageText` 0 to 16,384 bytes of UTF-8; the phone cuts a longer text at a character boundary and sets `textTruncated`. `senderAddress` 1 to 256 bytes (proposed) |
| `contactDisplayName` in `callStateChanged` and `phoneMessage` | At most 256 bytes (proposed) |
| Unacknowledged phone alerts (6.1) | 50 per computer, each kept at most 10 minutes, in memory only (proposed) |

## 9. Error codes

`versionUnsupported`, `untrustedPeer`, `duplicateSession`, `pairingRejected`, `sasMismatch`, `transferDeclined`, `transferNotFound`, `transferExpired`, `insufficientStorage`, `storageUnavailable`, `fileTooLargeForDestination`, `pathRejected`, `digestMismatch`, `entryDigestMismatch`, `partialDataLost`, `sourceChanged`, `sourceDeleted`, `sourceUnreadable`, `limitExceeded`, `rateLimited`, `busy`, `unsupportedMessageType`, `malformedMessage`, `permissionDenied`, `callUnsupported`, `cancelled`, `internalError`.

Every code belongs to one recovery class in `docs/testing/TRANSFER_RELIABILITY.md` section 4 (transient, needs the user, per entry, permanent). Both implementations keep that mapping in one place and test it.

## 10. Security considerations

- Man in the middle: prevented by trust-on-first-use with SAS confirmation, or by QR pairing. The SAS gives a 1 in 1,000,000 chance per attempt for an active attacker, and every attempt needs a user confirmation.
- Downgrade: the version preamble is bound into the Noise prologue.
- Replay: Noise transport keys are fresh per session, and nonces are never reused.
- Hostile input: enforce every limit in section 8, sizes and message counts alike, before allocating memory. Reject malformed JSON and unknown record types. Verify digests before data is committed.
- Handshake: lengths are checked before decryption, deadlines count complete frames, non-canonical public keys and Diffie-Hellman results of 32 zero bytes are rejected at a fixed step (4.2). A key can still have a few canonical aliases (a public key plus a point of small order), and anyone can create new keys at no cost, so per-fingerprint limits are always backed by per-address and total limits (section 8). Any failure ends the connection without retry or state rollback. Unauthenticated connections are limited per source address and in total (section 8).
- Keys and secrets: private keys are wiped from memory after use and never appear in errors, logs or traces. Release builds never log the handshake hash, the SAS or the pairing token. The pairing token is compared in constant time (D-06 rule 7).
- File system: path validation and name mapping in 7.8 and 7.9. Check free space before accepting an offer and again while receiving (7.6). Never replace an existing file (7.2).
- Privacy: Hidden sends nothing and keeps the listener closed, except while the pairing screen is open (4.6). Trusted only omits the device name. Message 2 carries no device details, so a device that only probes learns the fingerprint and nothing else (4.3). The fingerprint in beacons and in message 2 is stable and can be linked on one network. Rotating identifiers are a later improvement.
- Clipboard: items marked sensitive by the source OS are never sent. Clipboard transfers go only between trusted devices, within the limits of section 8, into a private cache, and prompt neither user (7.11). Copied files move only after a user on the receiving device asks for them. The receiver accepts a `files` transfer only as the answer to its own pending request. The source serves a request only from a trusted device that gets its clipboard items, and only for a copy that is still in its history (D-71).
- Phone alerts: caller numbers, contact names and message text travel only on presence sessions between trusted devices, and only when the phone's switch for that computer and the computer's subscription both allow it (6.1). The phone keeps unacknowledged alerts in memory for at most 10 minutes; the computer keeps its alert history in memory only (D-73). Message text and phone numbers never appear in logs.
- No compression in version 1.

## 11. Conformance vectors (`docs/protocol/vectors/`)

Created in Phase 1 by `wdt-test-engineer` from this specification:

1. Official Noise test vectors for `Noise_XX_25519_ChaChaPoly_SHA256`, copied with their license notice (MIT, noise-c).
2. SAS: handshake hash to six-digit code, including leading zeros.
3. Records: hex encodings of every record type, plus malformed cases. Stream order cases (7 item 5): a DataSegment with a gap or an overlap in `segmentOffset`, a DataSegment of a second chunk before the first chunk's ChunkEnd, and a ChunkEnd whose `chunkLength` differs from the bytes received, each `protocolViolation`.
4. Control messages: one valid JSON example per type, plus invalid examples (missing fields, too long, wrong enum values). A `deviceHello` and a `capabilitiesUpdate` with an unknown capability are valid, and the unknown capability is dropped (1).
5. Discovery datagrams: valid and invalid, and a valid datagram with an unknown capability (1).
6. Path rules: a table of accepted and rejected paths, with the expected error code.
7. BLAKE3 digests of reference chunks: empty, 1 byte, exactly 8 MiB, and 8 MiB plus 1 byte.
8. Resume: journal states and the expected `resumeState` message.
9. Entry digests: chunk digests and the resulting `entryDigest`, including the zero-byte file.
10. Name mapping: component and destination profile to the saved name, covering reserved names, forbidden characters, trailing dots, long components and case-insensitive collisions.
11. Large offsets: DataSegment records and resume states with chunk indexes of 512 and above.
12. Reliability scenarios in `reliability/`: event sequences for the transfer state machines and the expected outputs (TRANSFER_RELIABILITY.md, L1). They include acknowledgement batches closed by bytes, by count, by time and by a stream end (7.1); the per-stream window with full and short chunks (7 item 5); and the stream growth rule with a kept stream, a rejected stream and discarded windows (7.10).
13. Frames and handshakes with fixed keys: the exact bytes of all three handshake messages and the first transport records for given static and ephemeral keys and payloads (CROSS_LANGUAGE_NETWORKING.md).
14. Hostile public keys (`noise/hostile-public-keys.json`, written by the architect on 2026-12-14): five canonical low-order inputs (`lowOrderKey`), seven non-canonical encodings of low-order values and three non-canonical aliases of ordinary values (`nonCanonicalKey`), one accepted control case from RFC 7748, and each input as the `e` of message 1 (responder fails at `ee` while writing message 2) and of message 2 (initiator fails at `ee` while reading message 2). WP-1.2 adds the cases that need encryption: a hostile static key inside message 2 (`es` on the initiator) and inside message 3 (`se` on the responder).
15. Handshake limits (WP-1.2): message 1 of 31, 33 and 65,535 bytes, message 2 of 95 and 97 bytes, message 3 of 64 and 321 bytes, a transport frame of 16 bytes, a frame that arrives one byte at a time past its deadline, and tampered messages 2 and 3 (tag flip, truncation, reordering, wrong prologue), each with its expected failure kind.
16. Clipboard (WP-1.2): a valid `transferOffer` for each `clipboardContentKind`; invalid clipboard offers (`manifestStreaming: true`, a missing total, totals one past each limit, an `image` offer with two items), each with the expected `declined`; valid and invalid `clipboardItem` messages with `contentKind` `files` (21 listed items, `fileItemCount` 0 and 10,001, more listed items than `fileItemCount`, a `displayName` containing `/`); valid and invalid `clipboardFilesRequest` messages; the source's checks of 7.11 step 2 with each expected `transferCancel` reason, and a second request that supersedes the first; the receiver's decision table of 7.11 step 4, including a `files` offer that answers no request, one after the request timeout and one from another fingerprint; a manifest that passes the offered totals, with the expected `transferCancel` reason `limitExceeded`.
17. Phone alerts (WP-1.2, D-73): valid and invalid `phoneAlertState` (an unknown command, a repeated command; an unknown extra field is valid and ignored, section 12), `phoneAlertSubscription`, `phoneMessage` (`messageText` of 0 and 16,384 bytes, 16,385 bytes, a missing `textTruncated`, `senderAddress` empty and of 257 bytes, a `messageIdentifier` that is not a UUID version 4) and `phoneAlertAcknowledgement`; reliability sequences in `reliability/` for 6.1: nothing sent before the first subscription or while it is disabled; a kind that `phoneAlertState` does not share; a command outside `callCommandsAllowed`; kept alerts sent again on the next session and dropped as duplicates by the computer, which still acknowledges them; the 51st alert dropping the oldest; an alert older than 10 minutes dropped; a disabled subscription dropping the queue.

## 12. Later extensions (not version 1)

- Relay rendezvous: not planned for v2.0 (D-30, which supersedes D-19).
- Quick Share compatibility is a separate protocol in its own module (D-18).
- Reply to an incoming text message from the computer: not in v2.0, wanted in a later version (owner answer Q-57, D-73 status note). Version 1 needs no change for it. A later version adds a capability that the phone announces, an optional field of `phoneAlertState` that says whether the phone sends such replies for this computer, and a new message from computer to phone with a result message. A version 1 computer ignores the capability and the field (1). A later computer sends the new message only to a phone that announces the capability and allows the reply, and a version 1 phone that receives it anyway answers `unsupportedMessageType`. The reply is not added as a value of `callCommandsAllowed` or of `callCommand` `command`, because a version 1 receiver treats an unknown value there as malformed (11 items 4 and 17). Its decision entry sets the names, fields and limits.
