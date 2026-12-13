# WDT wire protocol, version 1

Status: DRAFT. Owner: `wdt-architect`, who finalizes it in WP-1.1 and freezes it at the end of Phase 1. After the freeze, any change needs a new decision entry and updated vectors in the same work package.

Both implementations (Kotlin in `android/core`, Rust in `desktop/crates`) must follow this document exactly. Where it is unclear, ask the architect and fix the document first.

## 1. Conventions

- Integers are unsigned and big-endian unless stated otherwise.
- Control messages are UTF-8 JSON objects with a `type` field. Field names are camelCase and unabbreviated, like the code. Unknown fields are ignored. An unknown `type` is answered with an `error` of code `unsupportedMessageType` and otherwise ignored.
- Text is NFC-normalized before it is sent. Timestamps are milliseconds since the Unix epoch (`...AtEpochMilliseconds`).
- Identifiers of transfers and clipboard items are lowercase UUID version 4 strings.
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
| `operatingSystemVersion` | string | For example `Android 4.4.4`, `Windows 11`, `Arch Linux` |
| `applicationVersion` | string | Semantic version |
| `tcpPort` | integer | Session port |
| `visibility` | string | `everyone` or `trustedOnly` (Hidden sends nothing) |
| `networkMedium` | string | `wifi`, `ethernet`, `unknown` |
| `wifiBand` | string | Optional: `2.4GHz`, `5GHz`, `6GHz` |
| `capabilities` | array of string | Subset of `transfer`, `clipboard`, `presence`, `callEvents`, `callAudioHandsFree` |
| `announcementSequence` | integer | Increments per datagram |

Timing: announce every 3 seconds for 15 seconds after start or a network change, then every 10 seconds. A user refresh sends a query. A peer is stale after 3 missed intervals and is then removed from the live list. A goodbye removes it at once.

## 4. Session establishment (TCP)

### 4.1 Version preamble (cleartext)

1. The initiator sends 8 bytes: `57 44 54 32` ("WDT2"), the highest supported protocol version (`01`), then 3 zero bytes.
2. The responder answers with 8 bytes: `57 44 54 32`, the selected version, a status byte (`00` ok, `01` version unsupported, `02` busy, `03` refused), then 2 zero bytes.
3. On any status other than `00`, both sides close.

### 4.2 Noise handshake

- Protocol name: `Noise_XX_25519_ChaChaPoly_SHA256`.
- Prologue: ASCII `WDT/2 prologue` followed by the 8 initiator preamble bytes and the 8 responder preamble bytes. This binds the version choice into the handshake.
- Every handshake message is sent as a 2-byte length followed by the message.

| Message | Pattern | Payload |
|---|---|---|
| 1, initiator to responder | `-> e` | empty |
| 2, responder to initiator | `<- e, ee, s, es` | responder `DeviceHello` JSON |
| 3, initiator to responder | `-> s, se` | initiator `DeviceHello` JSON |

Handshake payloads are at most 4,096 bytes. The whole handshake must finish within 10 seconds.

`DeviceHello` fields: `deviceName`, `deviceKind`, `platform`, `operatingSystemVersion`, `applicationVersion`, `protocolVersion`, `capabilities`, `maximumParallelStreams` (1 to 4). The initiator also sends `connectionPurpose`: `control`, `transferData` or `presence`. For `transferData` it adds `transferIdentifier` and `streamIndex` (1 to 3).

### 4.3 Trust check after the handshake

Each side computes the remote `deviceFingerprint` from the remote static key.

| Remote device | `control` | `transferData` | `presence` |
|---|---|---|---|
| Trusted | allowed | allowed for a known transfer | allowed |
| Unknown, local visibility `everyone` or a pairing screen open | allowed, user confirmation needed (SAS) | refused | refused |
| Unknown, other cases | refused | refused | refused |

Refusal: send `error` with code `untrustedPeer`, then close.

### 4.4 Short authentication string (SAS)

```
sasBytes  = HKDF-SHA256(inputKeyMaterial = handshakeHash, salt = 32 zero bytes, info = "WDT SAS v1", length = 8)
sasNumber = (first 4 bytes of sasBytes as unsigned 32-bit big-endian) mod 1,000,000
display   = sasNumber as 6 digits with leading zeros, shown as "482 913" or "482-913"
```

`handshakeHash` is the Noise handshake hash after message 3. Both sides compute the same value unless someone is in the middle.

### 4.5 QR pairing payload

`wdt://pair?version=1&host=<ip>&port=<port>&fingerprint=<64 hex>&token=<base32, 16 random bytes>&name=<url-encoded name>`

The token is valid for 120 seconds and only once. The scanning device connects, checks that the responder fingerprint equals `fingerprint`, then sends `pairingRequest` with the token. The showing device checks the token. Both directions are now authenticated, so no SAS comparison is needed. Without a QR code, both devices show the SAS and both users confirm it.

## 5. Record layer

After the handshake, every Noise transport message is sent as a 2-byte length followed by the ciphertext (at most 65,535 bytes). The plaintext (at most 65,519 bytes) is one record:

| Record type (byte 0) | Name | Body |
|---|---|---|
| `0x01` | ControlMessage | UTF-8 JSON, at most 65,518 bytes |
| `0x02` | DataSegment | `entryIndex` u32, `chunkIndex` u32, `segmentOffset` u32 (offset inside the chunk), then up to 65,506 payload bytes |
| `0x03` | ChunkEnd | `entryIndex` u32, `chunkIndex` u32, `chunkLength` u32, `blake3Digest` 32 bytes |
| `0x04` | Ping | empty |
| `0x05` | Pong | empty |

Keepalive: each side sends Ping when it has sent nothing for the Ping interval in section 8, and answers Ping with Pong. A session that receives nothing for the silence timeout in section 8 is dead (7.4).

## 6. Control messages

| `type` | Direction | Fields |
|---|---|---|
| `error` | either | `code`, `detail` (optional, for logs only) |
| `pairingRequest` | initiator to responder | `pairingToken` (optional, present for QR pairing) |
| `pairingConfirmation` | either | `sasConfirmed` (boolean) |
| `pairingResult` | either | `trusted` (boolean) |
| `transferOffer` | sender to receiver | `transferIdentifier`, `title`, `items` (array of `itemIndex`, `displayName`, `itemKind` = `file` or `folder`, optional `sizeBytes`, optional `entryCountEstimate`), optional `totalBytesEstimate`, optional `totalEntryCountEstimate`, `manifestStreaming` (boolean), `clipboardImage` (boolean), `sentAtEpochMilliseconds` |
| `transferDecision` | receiver to sender | `transferIdentifier`, `decision` = `accepted`, `declined`, `busy` or `insufficientStorage`, `trustSender` (boolean), `maximumParallelStreams` (1 to 4), optional `requiredBytes` and `availableBytes` (with `insufficientStorage`) |
| `manifestBatch` | sender to receiver | `transferIdentifier`, `entries` (array of `entryIndex`, `itemIndex`, `relativePath`, `entryKind` = `file` or `directory`, `sizeBytes`, `modifiedAtEpochMilliseconds`), `manifestComplete` (boolean). At most 500 entries per batch |
| `chunkAcknowledgementBatch` | receiver to sender | `transferIdentifier`, `acknowledgements` (array of `entryIndex`, `chunkIndexRanges` as `[first, last]` pairs). Sent every 250 ms or every 32 chunks |
| `chunkRejection` | receiver to sender | `transferIdentifier`, `entryIndex`, `chunkIndex`, `reason` = `digestMismatch` or `writeFailed`. The sender sends the chunk again |
| `entryEndBatch` | sender to receiver | `transferIdentifier`, `entries` (array of `entryIndex`, `sizeBytes`, `chunkCount`, `entryDigest`). See 7.2 |
| `entryCompletionBatch` | receiver to sender | `transferIdentifier`, `entries` (array of `entryIndex`, `outcome` = `verified` or `failed`, optional `errorCode`, optional `savedRelativePath` when mapping or a collision changed the name) |
| `entryRestart` | either | `transferIdentifier`, `entryIndex`, `reason` = `sourceChanged`, `entryDigestMismatch` or `partialDataLost`, optional `sizeBytes` and `modifiedAtEpochMilliseconds` (from the sender with `sourceChanged`). Both sides discard the entry's progress, and the sender starts it again from chunk 0 |
| `entryUnavailable` | sender to receiver | `transferIdentifier`, `entryIndex`, `reason` = `sourceDeleted`, `sourceUnreadable` or `sourceChanged`. The receiver deletes the entry's partial data and records it as failed |
| `transferPause` | either | `transferIdentifier`, `reason` = `userRequested`, `insufficientStorage` or `storageUnavailable` |
| `transferResumeRequest` | sender to receiver | `transferIdentifier` |
| `resumeState` | receiver to sender | `transferIdentifier`, `completedEntryIndexRanges`, `failedEntryIndexRanges`, `partialEntries` (array of `entryIndex`, `verifiedChunkIndexRanges`) |
| `transferCancel` | either | `transferIdentifier`, `reason` |
| `transferCompleted` | receiver to sender | `transferIdentifier`, `verifiedEntryCount`, `failedEntryCount`, `receivedBytes` |
| `clipboardItem` | either | `clipboardItemIdentifier`, `contentKind` = `text` or `link`, `text`, `createdAtEpochMilliseconds`, `sourceDeviceName`. Images travel as a transfer with `clipboardImage: true` |
| `presenceStatus` | either | `visibility`, optional `batteryPercent`, optional `charging` |
| `callStateChanged` | phone to computer | `callIdentifier`, `callState` = `ringing`, `active`, `held`, `ended` or `missed`, optional `phoneNumber`, optional `contactDisplayName`, optional `contactPhotoJpegBase64` (at most 32 KiB), `startedAtEpochMilliseconds` |
| `callCommand` | computer to phone | `callIdentifier`, `command` = `answer`, `decline`, `silenceRinger` or `replyWithMessage`, optional `messageText` |
| `callCommandResult` | phone to computer | `callIdentifier`, `command`, `outcome` = `done`, `unsupported` or `failed`, optional `detail` |
| `capabilitiesUpdate` | either | `capabilities` |

## 7. Transfer semantics

1. The sender opens a `control` session and sends `transferOffer`. The receiver answers `transferDecision`. Trusted senders can be accepted automatically when the receiver's setting allows it. When the known total size does not fit (7.6), the decision is `insufficientStorage`.
2. The sender opens `min(own maximum, decision maximum) - 1` extra `transferData` sessions. The control session also carries data, as stream 0.
3. The sender walks the selected items and sends `manifestBatch` messages while it walks. Sending of chunks starts before the walk is finished. `manifestComplete: true` marks the last batch.
4. Files are split into chunks of 8,388,608 bytes. The last chunk may be shorter. A zero-byte file has one chunk of length 0 whose digest is BLAKE3 of empty input. Offsets are 64-bit: `chunkIndex * 8388608` no longer fits in 32 bits from chunk index 512.
5. All segments of a chunk and its ChunkEnd travel on the same stream, in order. The sender spreads chunks over streams and sends small files back to back without waiting. Unacknowledged data per transfer is limited to 256 MiB.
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

Steps 2 and 3 may cover all chunks of one acknowledgement batch at once. The journal is SQLite in WAL mode with `synchronous=FULL`, so a committed transaction survives a power loss. A chunk that was not acknowledged may be lost in a crash; the sender sends it again.

The sender keeps its own journal: the manifest with the identity of each source (path or content URI, size, modification time) and the acknowledged chunks. It is enough to resume after the sender restarts.

### 7.2 Entry completion

1. `entryDigest` is BLAKE3 of the concatenation of the entry's 32-byte chunk digests in chunk index order. The sender computes it while reading. The receiver computes it from its journal.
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

## 8. Limits and timeouts

| Item | Limit |
|---|---|
| Control JSON | 65,518 bytes, nesting depth 8 |
| Top-level items per offer | 10,000 |
| Entries per transfer | 10,000,000 |
| Parallel streams per transfer | 4 including the control stream |
| Concurrent sessions per peer | 8 |
| Offers from unknown devices | 3 per minute per fingerprint, 10 per minute in total |
| Handshake | 10 seconds |
| Ping interval | 15 seconds without sending during a transfer, 30 seconds on idle sessions |
| Silence timeout | 60 seconds without any received record during a transfer, 120 seconds on idle sessions |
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
| Pairing token | 120 seconds, single use |
| Contact photo in call events | 32 KiB |

## 9. Error codes

`versionUnsupported`, `untrustedPeer`, `pairingRejected`, `sasMismatch`, `transferDeclined`, `transferNotFound`, `transferExpired`, `insufficientStorage`, `storageUnavailable`, `fileTooLargeForDestination`, `pathRejected`, `digestMismatch`, `entryDigestMismatch`, `partialDataLost`, `sourceChanged`, `sourceDeleted`, `sourceUnreadable`, `limitExceeded`, `rateLimited`, `busy`, `unsupportedMessageType`, `malformedMessage`, `permissionDenied`, `callUnsupported`, `cancelled`, `internalError`.

Every code belongs to one recovery class in `docs/testing/TRANSFER_RELIABILITY.md` section 4 (transient, needs the user, per entry, permanent). Both implementations keep that mapping in one place and test it.

## 10. Security considerations

- Man in the middle: prevented by trust-on-first-use with SAS confirmation, or by QR pairing. The SAS gives a 1 in 1,000,000 chance per attempt for an active attacker, and every attempt needs a user confirmation.
- Downgrade: the version preamble is bound into the Noise prologue.
- Replay: Noise transport keys are fresh per session, and nonces are never reused.
- Hostile input: enforce every limit in section 8 before allocating memory. Reject malformed JSON and unknown record types. Verify digests before data is committed.
- File system: path validation and name mapping in 7.8 and 7.9. Check free space before accepting an offer and again while receiving (7.6). Never replace an existing file (7.2).
- Privacy: Hidden sends nothing. Trusted only omits the device name. The fingerprint in beacons is stable and can be linked on one network. Rotating identifiers are a later improvement.
- Clipboard: items marked sensitive by the source OS are never sent.
- No compression in version 1.

## 11. Conformance vectors (`docs/protocol/vectors/`)

Created in Phase 1 by `wdt-test-engineer` from this specification:

1. Official Noise test vectors for `Noise_XX_25519_ChaChaPoly_SHA256`.
2. SAS: handshake hash to six-digit code, including leading zeros.
3. Records: hex encodings of every record type, plus malformed cases.
4. Control messages: one valid JSON example per type, plus invalid examples (missing fields, too long, wrong enum values).
5. Discovery datagrams: valid and invalid.
6. Path rules: a table of accepted and rejected paths, with the expected error code.
7. BLAKE3 digests of reference chunks: empty, 1 byte, exactly 8 MiB, and 8 MiB plus 1 byte.
8. Resume: journal states and the expected `resumeState` message.
9. Entry digests: chunk digests and the resulting `entryDigest`, including the zero-byte file.
10. Name mapping: component and destination profile to the saved name, covering reserved names, forbidden characters, trailing dots, long components and case-insensitive collisions.
11. Large offsets: DataSegment records and resume states with chunk indexes of 512 and above.
12. Reliability scenarios in `reliability/`: event sequences for the transfer state machines and the expected outputs (TRANSFER_RELIABILITY.md, L1).
13. Frames and handshakes with fixed keys: the exact bytes of all three handshake messages and the first transport records for given static and ephemeral keys and payloads (CROSS_LANGUAGE_NETWORKING.md).

## 12. Later extensions (not version 1)

- Relay rendezvous: not planned for v2.0 (D-30, which supersedes D-19).
- Quick Share compatibility is a separate protocol in its own module (D-18).
