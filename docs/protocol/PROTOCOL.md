# WDT wire protocol, version 1

Status: final for implementation (WP-1.1, 2026-12-22, D-76). Owner: `wdt-architect`. WP-1.2 (vectors), WP-1.3 (Rust) and WP-1.4 (Kotlin) build from this text and from the schemas in `docs/protocol/schemas/`. Gate G1 freezes it at the end of Phase 1. From now on any change needs a decision entry, updated schemas and updated vectors in the same work package. The protocol version stays `1`. Section 13 holds the revision history.

Both implementations (Kotlin in `android/core`, Rust in `desktop/crates`) must follow this document exactly. Where it is unclear, ask the architect and fix the document first.

## 1. Conventions

### 1.1 Encoding

- Binary integers are unsigned and big-endian. `u24` is 3 bytes, `u32` 4 bytes.
- A control message is one UTF-8 JSON object with a string member `type`, carried in one ControlMessage record (section 5). Field names are camelCase and unabbreviated, like the code.
- JSON is RFC 8259 JSON. A leading zero (`01`), `NaN`, comments, a trailing comma and a raw control character U+0000 to U+001F inside a string (a raw TAB included) are syntax errors.
- JSON integers are 0 to 9,007,199,254,740,991 (2^53 - 1), written as digits only: no sign, no fraction, no exponent. `1.0`, `1e3`, `1E3`, `-0` and `-1` are invalid integers.
- Booleans are JSON `true` and `false`, never strings or numbers.
- A string where an integer or a boolean belongs (`"1"`, `"true"`) makes the message malformed. kotlinx.serialization accepts both by default and converts them, so the check is explicit (1.3).
- An optional field without a value is omitted. `null` is never a valid value of any field.
- Member names are unique within each object. A repeated member name at any level makes the message malformed, whatever its value.
- Strings are Unicode text. An escape that decodes to an unpaired surrogate (for example `"\ud800"`) makes the message malformed.
- Text that comes from a user or a file system is NFC-normalized by the sender before it is sent. Receivers neither normalize nor check normalization.
- Sums of sizes and byte counts (the totals of 7 item 3, 7.6 and 7.11, `receivedBytes`) use checked arithmetic on integers of at least 64 bits. A sum that would pass 2^53 - 1 counts as passing the limit; it never wraps or saturates silently.
- "Bytes" in a length limit means UTF-8 bytes of the decoded string. "Code points" means Unicode scalar values; only `deviceName` is limited that way.
- Timestamps are milliseconds since the Unix epoch on the sender's wall clock, in fields named `...AtEpochMilliseconds`. No rule of this protocol orders or expires anything by a peer's timestamp.
- Identifiers of transfers, clipboard items, calls and messages are lowercase UUID version 4 strings, pattern `^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$`. Each side creates them with its secure random generator.
- Identifiers are scoped by peer. Both sides key every transfer, clipboard file request, journal entry and outcome record by the pair (peer `deviceFingerprint`, `transferIdentifier`), and calls and messages by (phone fingerprint, identifier). The same identifier from two peers names two unrelated things: an `image` transfer reuses its clipboard item identifier for every receiver, and a requester chooses the identifier of its request (7.11), so other peers may know or pick an identifier. A message that names an identifier this device holds only for another peer is answered as for an unknown transfer (7.3 step 8).
- Hex text is lowercase. Fingerprints and BLAKE3 digests are 64 lowercase hex characters. Uppercase hex is malformed (section 2).

### 1.2 Schemas

`docs/protocol/schemas/` holds one JSON Schema (draft 2020-12) per control message (`<type>.schema.json`), plus `common.schema.json` (shared definitions), `control-message.schema.json` (the first decoding step), `connection-intent.schema.json` (4.2), `discovery-payload.schema.json` (section 3) and `trace-event.schema.json` (7.15).

- The schemas are normative. Every field, type, enum value, range and presence condition of a message is in its schema.
- Two annotation keywords are normative as well: `minimumUtf8ByteLength` and `maximumUtf8ByteLength` limit a string's UTF-8 byte length. `minLength` and `maxLength` count code points, as JSON Schema defines. Standard validators ignore unknown keywords, so every tool that validates against these schemas, the vector generator included, enforces these two itself.
- A schema does not list `additionalProperties`, because unknown members are ignored (1.3). The trace schema is the exception: a trace line has no unknown fields.
- Rules that span fields and that a schema cannot express are written under "Cross-field rules" in section 6. They are part of the message's validity.
- When a schema and this text disagree, that is a defect of the specification: report it to the architect. Neither implementation picks one.

### 1.3 Receiving a control message

A receiver decodes a ControlMessage record in four steps (CROSS_LANGUAGE_NETWORKING.md section 3):

1. Structure. The body is valid UTF-8 and one syntactically valid JSON object (RFC 8259, 1.1), at most 8 levels deep (the top-level object is level 1, and each nested object or array adds one), with exactly one member `type`, which is a string. A failure ends the session with `protocolViolation` (section 5).
2. Type. A `type` that the receiver does not know is answered with `error` code `unsupportedMessageType` and otherwise ignored. The session continues.
3. Validity. A known type is malformed when it breaks a lexical rule of 1.1 (a repeated member name at any level, a `null`, a number that is not a plain integer from 0 to 2^53 - 1, an unpaired surrogate), its schema (for example with a string where the schema has an integer or a boolean), or a cross-field rule. The receiver handles it as 6.2 says.

Every implementation checks steps 1 and the lexical rules of step 3 in its own pass over the body, before any JSON library decodes it, whatever the library would reject by itself. No field of version 1 is ever `null` or a non-integer number, so the pass needs no knowledge of the message type. A lexical failure of a known type is reported as step 3; an unknown type gets the answer of step 2. The pass:

- tokenizes the whole body, unknown members and every value nested in them included, because both libraries skip an unknown member without checking repeated names, `null`, number forms or surrogates in it, and kotlinx.serialization skips it without checking its syntax. The rules of 1.1 apply inside unknown members as well, so a later version adds no `null`, non-integer number or repeated name anywhere (section 12);
- compares member names after unescaping, code point by code point and without normalization: `{"a":1,"\u0061":2}` repeats the name `a`, and `type` next to `\u0074ype` is a second `type` member (step 1);
- owns the depth rule of step 1 and counts unknown members too. The libraries' own limits (400 levels in kotlinx.serialization, 128 in `serde_json`, none in either for a skipped value) never decide.

A string where the schema has an integer or a boolean (`"1"`, `"true"`) needs the field's type, so the type-free pass cannot see it. Either the pass, given the field types of the known message, or the field decode rejects it; a check on the decoded object is too late, because kotlinx.serialization has already turned `"1"` into `1` and `"true"` into `true`. `serde_json` rejects both for typed fields by default.

Implementation notes for WP-1.3 (Rust, `wdt-protocol`) and WP-1.4 (Kotlin, `core/protocol`):

- Kotlin: the decoding `Json` instance sets `ignoreUnknownKeys = true`, `coerceInputValues = false` and `isLenient = false`, and keeps `allowSpecialFloatingPointValues`, `allowComments` and `allowTrailingComma` at their default `false`; the encoding settings of CROSS_LANGUAGE_NETWORKING.md section 3 stay. Integer and boolean fields of known messages decode with serializers that refuse a quoted JSON primitive, unless the pass checks them. The body bytes become text through a `CharsetDecoder` with `CodingErrorAction.REPORT`, never through `String(bytes, Charsets.UTF_8)`, which replaces invalid bytes silently.
- Rust: `serde_json` is used without the features `arbitrary_precision` and `unbounded_depth`. Cargo unifies features across a build, so the check covers the whole dependency graph of `wdt-desktop` and `wdt-cli`, not only the manifest of `wdt-protocol`. Fields of known messages are typed (`u64`, `bool`), never `serde_json::Value`.

4. Place. A valid message that its session purpose, its direction or the current state does not allow (4.9) is answered with `error` code `unexpectedMessage` and otherwise ignored.

Unknown members are ignored at every level, so a later version can add optional fields (section 12). An enum value that the receiver does not know makes the message malformed, with one exception: a capability string that the receiver does not know is ignored, in discovery datagrams, `deviceHello` and `capabilitiesUpdate` alike, and so is a repeated capability. A later version adds capabilities without breaking version 1.

## 2. Identity

- Each installation generates one static X25519 key pair on first start (D-06).
- `deviceFingerprint` = SHA-256 of the 32-byte static public key, written as exactly 64 lowercase hex characters. That is the only text form: in messages, datagrams, the QR code (4.5) and files such as the trust export. A fingerprint with an uppercase letter, or of another length, is malformed (spike S2: the Rust prototype already rejected it, the Kotlin one did not check).
- Display form, for people only: the first 8 bytes as uppercase hex pairs joined by colons, prefixed with "SHA-256" in the UI: `4F:A2:91:0C:7E:13:B8:55`. The display form never travels.
- Fingerprints are compared as 32 bytes, unsigned, from the first byte (4.7).
- "Reset identity" in settings creates a new key pair. All peers then see a new device and must pair again. It also deletes every entry of the trust store, so this device trusts no peer afterwards, and invalidates every pairing token it has shown. It closes every open session and ends every unfinished transfer at once (4.3 "Trust changes").

## 3. Discovery (UDP)

Group `239.255.47.1`, port `47001`. Fallback: the subnet broadcast address on the same port. Replies are unicast to the sender's address and port.

Datagram layout:

| Offset | Size | Field |
|---|---|---|
| 0 | 4 | Magic `57 44 54 44` ("WDTD") |
| 4 | 1 | Protocol version, `1` |
| 5 | 1 | Datagram kind: `1` announce, `2` query, `3` reply, `4` goodbye |
| 6 | rest | UTF-8 JSON payload, 2 to 1,200 bytes, schema `discovery-payload.schema.json` |

All four kinds carry the same payload:

| Field | Type | Notes |
|---|---|---|
| `deviceFingerprint` | string | Always present (section 2) |
| `deviceName` | string | 1 to 64 code points. Present exactly when `visibility` is `everyone` |
| `deviceKind` | string | `phone`, `tablet`, `laptop`, `desktop` |
| `platform` | string | `android`, `windows`, `linux` |
| `operatingSystemVersion` | string | 1 to 64 bytes, for example `Android 4.4.4`, `Windows 11`, `Debian 13` |
| `applicationVersion` | string | Semantic version 2.0.0 text, 1 to 64 bytes |
| `tcpPort` | integer | Session port, 1 to 65,535 |
| `visibility` | string | `everyone` or `trustedOnly` (Hidden sends nothing) |
| `networkMedium` | string | `wifi`, `ethernet`, `unknown` |
| `wifiBand` | string | Optional: `2.4GHz`, `5GHz`, `6GHz` |
| `capabilities` | array of string | At most 32 values, each 1 to 64 characters of the form `^[a-z][A-Za-z0-9]*$`. Version 1 defines `transfer`, `clipboard`, `presence`, `callEvents`, `callAudioHandsFree` and `messageEvents` (the device can forward incoming text messages, 6.1). Unknown and repeated values are ignored (1.3) |
| `announcementSequence` | integer | 0 to 4,294,967,295. Increments per datagram and wraps to 0. Receivers do not reject a datagram for its value |

Rules:

1. Timing: announce every 3 seconds for 15 seconds after start or a network change, then every 10 seconds. A user refresh sends a query. A peer is stale after 3 missed intervals and is then removed from the live list. A goodbye removes it at once.
2. A device that receives a query answers with a reply: at most one reply per source address per second and 20 replies per second in total (section 8). Queries dropped by rule 7 get no reply.
3. A Hidden device sends no datagram of any kind, queries and goodbyes included. It still reads datagrams, so its own list stays current.
4. A datagram with the wrong magic, another protocol version, an unknown kind, a payload outside the limits, or a payload that fails its schema is dropped without a reply and without a log line per datagram. Datagrams are unauthenticated, so nothing in them is trusted beyond choosing whom to connect to (4.3).
5. A datagram that carries the receiver's own fingerprint is dropped.
6. The live peer list has one entry per fingerprint, holding the source address and payload of the newest datagram the entry took and the time of that datagram. It holds at most 256 entries, and at most 4 entries per source address. A datagram other than a goodbye, with fingerprint F from address A:
   - F listed at A: the entry is refreshed.
   - F listed at another address: the entry moves to A and is refreshed, because devices change addresses. When A already holds 4 entries, the move is decided as an addition at a full address (next item); when that adds nothing, the entry stays at its address and is not refreshed. A move never changes the number of entries, so the 256 limit does not apply to it.
   - F not listed: it is added when both limits allow it. When A holds 4 entries, the address limit alone decides, also when the list holds 256: a trusted F (4.3) replaces the unknown entry at A whose last datagram is oldest; nothing is added when A holds only trusted entries or F is unknown. When A has room and the list holds 256 entries: a trusted F replaces the unknown entry of the whole list whose last datagram is oldest; nothing is added when the list holds only trusted entries or F is unknown.
   Ties between equally old entries go to the lowest fingerprint in byte order. A goodbye removes the entry of its fingerprint from whatever address it comes, and staleness (rule 1) counts per entry. One fingerprint holds one entry however many addresses send it, so a trusted fingerprint replaces at most one unknown entry when it is added, and one more for each move into a full address. Unknown announcements only take free entries: a flood of unknown announcements never removes a listed peer and never keeps a trusted device out. A spoofed trusted fingerprint gives no capability beyond what datagrams give already: any device in the subnet can remove any listed peer with a spoofed goodbye, because datagrams are unauthenticated (rule 4), and a connection to a spoofed entry fails the initiator check (4.3). A reply carries only the replying device's own payload (rule 2), never entries of its list.
7. A datagram is dropped when its source address is not a local address (4.6) or not inside the subnet of the interface that received it.

## 4. Session establishment (TCP)

### 4.1 Version preamble (cleartext)

1. The initiator sends 8 bytes: `57 44 54 32` ("WDT2"), its highest supported protocol version (`01`), then 3 zero bytes.
2. The responder answers with 8 bytes: `57 44 54 32`, the selected version, a status byte, then 2 zero bytes. The selected version is the lower of the two highest versions.
3. Status bytes:
   - `00` ok;
   - `01` version unsupported: the initiator's highest version is 0, so no common version exists;
   - `02` busy: the responder cannot serve a session now (it is starting, shutting down, or its identity is not loaded). The initiator treats it as a transient failure with the backoff of 7.3;
   - the selected version byte has a meaning only with `00`. With `01` and `02` a version 1 responder writes 0, and the initiator ignores the byte, so a later version may put a hint there: `01` with a non-zero byte is still `versionUnsupported`, and `02` with any byte is still busy;
   - `03` and above: reserved, never sent in version 1. An initiator that receives one treats it as `preambleInvalid`.
4. On any status other than `00`, both sides close. The initiator reports `versionUnsupported` for `01`.
5. Failure kind `preambleInvalid`: wrong magic, reserved bytes that are not zero, a reserved status, or, with status `00` only, a selected version of 0 or above the initiator's highest.
6. The preamble belongs to the handshake phase: its deadlines and its failure handling are those of 4.2.

### 4.2 Noise handshake

Hardened on 2026-12-14 after the security review of spike S1 (D-06 rules 1 to 6). The numbers were confirmed in WP-1.1 (D-76): spike S1 measured the whole XX handshake at 8.4 ms on the API 19 emulator and 2.8 ms on API 37, so a frame deadline of 5 seconds leaves a margin of more than 500 times on the slowest device while it bounds a connection that trickles bytes.

- Protocol name: `Noise_XX_25519_ChaChaPoly_SHA256`.
- Prologue: ASCII `WDT/2 prologue` followed by the 8 initiator preamble bytes and the 8 responder preamble bytes. This binds the version choice into the handshake.
- Every handshake message is sent as a frame: a 2-byte length, then the message.

| Message | Pattern | Payload | Message length |
|---|---|---|---|
| 1, initiator to responder | `-> e` | empty | exactly 32 bytes |
| 2, responder to initiator | `<- e, ee, s, es` | empty | exactly 96 bytes |
| 3, initiator to responder | `-> s, se` | `connectionIntent` JSON, 1 to 256 bytes | 65 to 320 bytes |

Message 2 is 32 bytes of `e`, 48 bytes of encrypted `s` and the 16-byte tag of the empty payload. Message 3 is 48 bytes of encrypted `s`, then the payload and its 16-byte tag.

`connectionIntent` (schema `connection-intent.schema.json`): `connectionPurpose` = `control`, `transferData` or `presence`. With `transferData` it adds `transferIdentifier` and `streamIndex` (1 to 3); with the other purposes neither field is present. It follows the JSON rules of section 1; a payload that breaks them or the schema is failure kind `handshakePayloadInvalid` (rule 4). The responder needs it for the trust check in 4.3. The device details travel later, in `deviceHello` (4.3, section 6).

Rules:

1. Lengths first. Message 1 is exactly 32 bytes: the initiator's `e` and nothing else. A longer message 1 would carry a payload that nothing authenticates yet, so it is rejected. More generally, each side reads the 2-byte frame length and checks it against the table before it reads the body. A wrong length ends the handshake with failure kind `handshakeMessageLength`, without reading or decrypting the body.
2. Deadlines. The handshake phase lasts from the moment the TCP connection is accepted or established until the side has received the other side's `deviceHello` (4.3). It must finish within 10 seconds. Within that phase, each frame (the preamble and each handshake message) must be complete within 5 seconds after the side starts waiting for it. A deadline counts complete frames, never bytes: bytes that arrive slowly do not extend it. A missed deadline is failure kind `handshakeDeadline`.
3. Hostile public keys. Inside every Diffie-Hellman operation (ee, es, se), each side checks the remote public key first: a key with bit 255 set, or with a value of p = 2^255 - 19 or more, is failure kind `nonCanonicalKey`. It then checks the result: 32 zero bytes, compared in constant time, are failure kind `lowOrderKey`. Both checks run in the first Diffie-Hellman operation that uses the key, before the result is mixed into the handshake state:
   - a hostile `e` in message 1 fails on the responder at `ee` inside the writing of message 2, before any byte of message 2 is sent;
   - a hostile `e` in message 2 fails on the initiator at `ee` inside the reading of message 2, before the encrypted static key is decrypted;
   - a hostile `s` fails at `es` on the initiator (message 2) or at `se` on the responder (message 3), before that message's payload is decrypted.
   Every case in `vectors/noise/hostile-public-keys.json` must fail with its stated failure kind at its stated step, and the control case must succeed (D-06 rule 1).
4. Payloads. Message 1 and message 2 carry empty payloads; any other payload is `handshakeMessageLength`. A message 3 payload that is not valid `connectionIntent` JSON is failure kind `handshakePayloadInvalid`. A failed decryption is failure kind `handshakeDecryptionFailed`.
5. Any failure ends the connection. Every failure in the preamble or the handshake closes the connection with an abort (CROSS_LANGUAGE_NETWORKING.md section 4), and no `error` message is sent, because no secure channel exists yet. The connection retries nothing, and the handshake state is discarded. An implementation never continues from a state rolled back before the failed message. A new attempt is a new connection, and the limits of section 8 count it.
6. Failure kinds: `preambleInvalid`, `handshakeMessageLength`, `handshakeDeadline`, `nonCanonicalKey`, `lowOrderKey`, `handshakeDecryptionFailed`, `handshakePayloadInvalid` and `remoteKeyMismatch` (4.3). Both implementations use these names in their error types and in the `failureKind` field of the `sessionClosed` trace event (7.15), next to the `TransportFailure` value in its `reason` (`protocolViolation`, or `silenceTimeout` for `handshakeDeadline`). The vectors name the expected failure kind.

### 4.3 Trust checks and device details

Two checks run at fixed points of the handshake, and the device details are exchanged only after them.

**Initiator check**, after it has read message 2 and before it writes message 3. It computes the responder's `deviceFingerprint` from the remote static key and compares it with the fingerprint it expects:

- QR pairing: the `fingerprint` of the QR code (4.5);
- a trusted device: the fingerprint in the trust store;
- a device chosen from discovery: the fingerprint of its beacon;
- a manual address without a known fingerprint: no comparison, and only a `control` connection for pairing (SAS) is allowed.

On a mismatch the initiator ends the handshake with failure kind `remoteKeyMismatch` and never sends message 3. The wrong device therefore never learns the initiator's static key or intent.

**Responder check**, after it has read message 3 and before it sends or accepts any application record. It computes the initiator's `deviceFingerprint` and applies the first row of this table that matches, for the `connectionPurpose` of `connectionIntent`:

| Remote device | `control` | `transferData` | `presence` |
|---|---|---|---|
| Trusted by pairing (4.8) | allowed | allowed for an unfinished transfer that this device accepted from it (7.3 step 11) | allowed |
| Trusted from an incoming offer only (7 item 2) | allowed | allowed for an unfinished transfer that this device accepted from it | refused |
| Unknown, local visibility `everyone` | allowed: pairing (4.8), an offer (7 item 1), and the resume or cancel of a transfer that this device accepted from it | refused | refused |
| Unknown, local visibility not `everyone`, pairing screen open | allowed: pairing (4.8) only, plus the resume or cancel of a transfer that this device accepted from it | refused | refused |
| Unknown, with an unfinished transfer that this device accepted from it | allowed for that transfer only | refused | refused |
| Unknown, other cases | refused | refused | refused |

- Refusal: send `error` with code `untrustedPeer` as the only record, then close.
- "For that transfer only": the first message of the session after the `deviceHello` exchange must be an `entryRestart`, a `transferResumeRequest` or a `transferCancel` of such a transfer. Anything else is answered with `error` code `untrustedPeer`, and the session closes.
- "Pairing only": the first message after the `deviceHello` exchange must be `pairingRequest`, or one of the transfer messages that the row allows. A `transferOffer` is answered with `error` code `untrustedPeer`, and the session closes.
- Binding deadline: a `control` session from an unknown device must become bound (4.9) within 10 seconds after the `deviceHello` exchange (section 8). Otherwise the responder closes it, so idle sessions cannot hold the slots of section 8.
- A transfer from an unknown sender runs on the control session alone: its decision offers one stream (7 item 2), unless the receiver's user chose to trust the sender.

**Trust changes.** Each side checks its trust store as it is now, not as it was at the handshake, before it processes each message. When the peer's trust is removed after the session was allowed, or this device resets its identity, the change acts on every open session with the peer at once, without waiting for a message: the side sends the `transferCancel` of the items below where they apply, then `error` code `untrustedPeer` as the last record of the session, and closes it. A message that was in flight or not yet processed when the change happened is never processed and gets no answer of its own; the check before each message guarantees that. A later session from the removed device comes from an unknown device and gets the row of the table above. Raising trust (pairing, or "Trust this device") never closes a session, and neither does a change of visibility or of the pairing screen: those apply to new sessions (4.6).

- Removing a trusted device closes every session with that fingerprint at once, drops the phone alerts queued for it (6.1), forgets its pending clipboard file requests, and ends every unfinished transfer with it as cancelled with reason `userRequested`, sending `transferCancel` first on an open `control` session of that transfer. A removed device that later connects is unknown, and no transfer remains for the "unfinished transfer" rows.
- "Reset identity" (section 2) deletes every trust store entry and invalidates every pairing token shown on this device, then does the same as a removal for every peer: every session closes, a pairing session included, every queue and pending request is dropped, and every unfinished transfer ends as cancelled. A paired device that was stolen keeps its own key, so without the deletion this device would still accept its presence sessions and send it phone alerts after the reset.
- Downgrading trust from pairing to "from an incoming offer only" never happens; pairing (4.8) upgrades a device trusted from an offer.

**Device details.** After its own check has passed, each side sends `deviceHello` (section 6) as its first record: the initiator right after message 3, the responder right after its check. The first record that a side receives must be `deviceHello`, or `error` from the responder. Anything else is `protocolViolation`. So is a first `deviceHello` that is longer than 4,096 bytes (section 8; checked before decoding) or that fails any decoding step of 1.3: unlike other messages it is not answered with `error` and ignored (6.2), because the session cannot continue without it. No other record is sent or processed before the peer's `deviceHello` has arrived. The `protocolVersion` of `deviceHello` must equal the version selected in the preamble, or the session ends with `protocolViolation`.

### 4.4 Short authentication string (SAS)

```
sasBytes  = HKDF-SHA256(inputKeyMaterial = handshakeHash, salt = 32 zero bytes, info = "WDT SAS v1", length = 8)
sasNumber = (first 4 bytes of sasBytes as unsigned 32-bit big-endian) mod 1,000,000
display   = sasNumber as 6 digits with leading zeros, shown as "482 913" or "482-913"
```

`handshakeHash` is the Noise handshake hash after message 3. Both sides compute the same value unless someone is in the middle. HKDF is RFC 5869 with salt and info, not the Noise-internal HKDF (D-06 rule 10).

### 4.5 QR pairing payload

```
wdt://pair?version=1&host=<IPv4 address>&port=<port>&fingerprint=<64 lowercase hex>&token=<26 base32 characters>&name=<percent-encoded name>
```

Grammar:

- Scheme `wdt`, host `pair`, no path, no fragment. The whole URI is ASCII and at most 512 bytes.
- `version`: a decimal number from 1, without leading zeros; `1` is this version. A code with any other such number was made by a newer version of WDT: the scanner shows "made by a newer version of WDT", does not use it, and checks no other parameter, because a later version may change them. The scanner compares the text with `1`, so a number of any length counts as newer and is never parsed into an integer. `0`, `01` and an empty value make the code invalid.
- `host`: a dotted IPv4 address, four decimal numbers 0 to 255 without leading zeros, that is a local address (4.6). Any other address makes the QR code invalid, before any connection is attempted.
- `port`: decimal, 1 to 65,535, without leading zeros.
- `fingerprint`: the text form of section 2.
- `token`: 16 random bytes in RFC 4648 base32, uppercase, without padding: exactly 26 characters from `A` to `Z` and `2` to `7`. The last character carries 2 padding bits, which must be zero, so it is one of `A`, `E`, `I`, `M`, `Q`, `U`, `Y` and `4`, and each token has exactly one text form. A token with a padding bit set makes the QR code invalid and a `pairingRequest` malformed. It is compared as the 16 decoded bytes. The `pairingToken` of `pairingRequest` carries the same 26 characters.
- `name`: the showing device's name, UTF-8, percent-encoded as RFC 3986 requires for a query value, 1 to 64 code points after decoding. It is shown to the user only.
- Every parameter appears exactly once, in any order. A missing, repeated or invalid parameter makes the QR code invalid, and the scanner shows "not a WDT pairing code". Unknown parameters are ignored.
- Order of checks, stopping at the first failure: (1) the URI as a whole: ASCII, at most 512 bytes, scheme, host, no path, no fragment (invalid code); (2) `version`: present exactly once and of the form above (invalid code), then a value other than `1` (newer version); (3) every other parameter (invalid code); (4) the local address rule for `host` (4.6, invalid address).

The token is valid for 120 seconds from the moment it is shown, and only once: a `pairingRequest` that the showing device reads less than 120,000 ms after that moment, on its monotonic clock, can use it; at 120,000 ms it has expired (section 8, periods). The scanning device connects and checks that the responder fingerprint equals `fingerprint` before it sends handshake message 3 (4.3). After the `deviceHello` exchange it sends `pairingRequest` with the token (4.8). The showing device compares the token in constant time (D-06 rule 7). A wrong token ends the attempt with `pairingRejected` and does not use up the valid token. Both directions are now authenticated, so no SAS comparison is needed. Without a QR code, both devices show the SAS and both users confirm it.

### 4.6 Listener and visibility

| Local visibility | TCP listener |
|---|---|
| `everyone` | open |
| `trustedOnly` | open |
| Hidden | closed; open only while the pairing screen ("Show code") is open |

- An untrusted device that connects to an open listener learns only the fingerprint (from message 2), which the beacons already show. Message 2 carries no payload, and `deviceHello` follows only after the trust check (4.3).
- Local addresses only. A device opens TCP connections only to IPv4 addresses in 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16 or 169.254.0.0/16, and never to the broadcast address of a local subnet or to 255.255.255.255. Loopback (127.0.0.0/8), 0.0.0.0/8, multicast, and every other address are refused before the connect, whatever the address came from: a QR code (4.5), manual entry, discovery, or the address that last worked (7.3 step 3). A refused QR code or manual entry is shown as an invalid address. The preamble and handshake message 1 therefore never leave the local network. The listener closes a connection from a source address outside these ranges at once, like one over a limit.
- Outgoing connections work in every mode. Sessions that are open when the device becomes hidden stay until they end. Connections to a hidden device fail, so the sender of an incoming transfer waits (7.3) until the device becomes visible again.
- Every accepted connection first passes the limits of section 8: new connections per source address, pending handshakes and sessions from unknown devices. A connection over a limit is closed at once with an abort, before the preamble is read, and the initiator treats that as a transient failure with the backoff of 7.3.
- A pending handshake is a connection that has not yet received the peer's `deviceHello`. A session from an unknown device counts from the responder check until it closes.

### 4.7 Simultaneous connections

Two sessions between the same two devices are duplicates when they have the same `connectionPurpose` and one of these holds:

- both are `presence` sessions;
- both are `control` sessions without a transfer or pairing attempt yet;
- both belong to the same transfer: `control` sessions of that transfer, or `transferData` sessions with the same `streamIndex`.

The rule, applied by each side when the `deviceHello` exchange of the newer session completes, and again when a `control` session becomes bound to a transfer (4.9):

1. Same initiator: the newest session wins, and the older one is closed (7.3 step 7).
2. Different initiators, because both devices connected to each other at the same moment: the session whose initiator has the smaller `deviceFingerprint` survives. The other session is closed gracefully with `error` code `duplicateSession`. Both sides compute the same answer, so exactly one session survives.
3. A request that was waiting on the closed session (a `transferOffer`, a `pairingRequest` or a `clipboardFilesRequest`) is sent again on the surviving session. Offers are idempotent by `transferIdentifier` (7.5), and so are clipboard file requests (7.11 step 2). A repeated `pairingRequest` within one pairing attempt is ignored.

Sessions count toward "Concurrent sessions per peer" (section 8) only after these rules have run, so duplicates cannot fill the limit. The limit counts the sessions in both directions together. A new session beyond the limit is refused with `error` code `limitExceeded`. A sender never opens a session that would pass the limit as far as it can count, and it does not retry a refused `transferData` session before the next reconnect of the transfer (7.3).

### 4.8 Pairing

A pairing attempt runs on one `control` session, opened by the device that started pairing (the initiator of 4.3). It always runs in full, also when the other device is already trusted, and it ends when the side has sent and received one `pairingResult`.

1. Start. After the `deviceHello` exchange, the initiator sends `pairingRequest`: with `pairingToken` for QR pairing (4.5), without it for SAS pairing. A device runs one attempt at a time. A `pairingRequest` that arrives while another attempt runs:
   - carries a token that is valid on this device (4.5), and the running attempt is an incoming SAS attempt whose local user has not answered yet: the new attempt takes over. This device first sends `pairingResult` `trusted` false, `failureReason` `busy`, on the session of the running attempt, which then ends as rule 6 says. Only a device that read this device's QR code can do this, so a stranger cannot hold pairing open against it;
   - in every other case, gets `pairingResult` `trusted` false with `failureReason` `busy`.
   The local user sees every incoming attempt and can cancel it (rule 4). Requests from unknown devices count toward the rate limit of section 8, and a request over the limit is answered with `error` code `rateLimited`, then the session closes. A request whose token is valid on this device (rule 2, compared in constant time) is checked first, is never limited and never counts, so a stranger who sends requests under new keys cannot block QR pairing; a wrong or missing token counts as before.
2. QR pairing. The showing device checks the token: it was shown on this device, it is still valid, it was not used, and it matches in constant time. If so, it marks the token used, stores the initiator as trusted by pairing, and sends `pairingResult` `trusted` true. Otherwise it sends `pairingResult` `trusted` false with `failureReason` `pairingRejected`, and the token stays valid. The scanning device answers the showing device's result with its own: `trusted` true after it has stored the showing device as trusted, or `trusted` false with the same `failureReason`. A `pairingConfirmation` in QR pairing is `unexpectedMessage`.
3. SAS pairing. Both devices show the SAS (4.4). Each side sends one `pairingConfirmation` when its user answers: `sasConfirmed` true for "Codes match", false for "Codes don't match".
   - A side that has sent and received `sasConfirmed` true stores the peer as trusted by pairing, then sends `pairingResult` `trusted` true.
   - A side that has sent or received `sasConfirmed` false sends `pairingResult` `trusted` false with `failureReason` `sasMismatch`.
4. Cancel and timeout. A user who cancels, on either device and at any point before the side's result is sent, sends `pairingResult` `trusted` false with `failureReason` `cancelled`. Each side runs a pairing timer of 120 seconds (section 8) from sending or receiving `pairingRequest` until it has sent and received a `pairingResult`. It fires when 120,000 ms have passed; a `pairingResult` read at that moment counts as read after the timer fired. When it fires before the side has sent its result, the side sends `pairingResult` `trusted` false with `failureReason` `pairingTimedOut`. When it fires after, the side closes the session, because the session closes when its attempt ends (4.9), and ends the attempt as rule 6 says for a session that closes before both results; this holds for the responder too.
5. Results. Each side sends exactly one `pairingResult`, as its last pairing message. A side that receives `pairingResult` false before it has sent its own answers with `pairingResult` false and the same `failureReason`. A side that receives `pairingResult` true when the rules above do not allow it yet (in SAS pairing, before both confirmations) answers `error` code `unexpectedMessage` and ends the attempt with `pairingResult` false, `failureReason` `cancelled`. A side that stored trust and then receives `pairingResult` false in the same attempt restores the trust state from before the attempt: a device that was trusted before stays trusted, with its earlier trust source.
6. End. After it has sent and received a result, the initiator closes the session. A session that closes before a side has both sent and received a result ends the attempt on that side: it keeps a trust that it stored after a `trusted` true result it sent, and stores nothing otherwise. Pairing is never resumed; the user starts again.
7. One-sided trust. When the connection fails between one side's `trusted` true and the other side's result, one device may trust the other while the other does not. This is accepted: the trusting device lists the other as trusted, and the user can remove it or pair again. It never weakens a trust check, because each side checks only its own store.

### 4.9 Session purposes and the messages they carry

| Purpose | Messages allowed after the `deviceHello` exchange |
|---|---|
| Every purpose | `error`; Ping and Pong records |
| `control` | One pairing attempt (`pairingRequest`, `pairingConfirmation`, `pairingResult`), or one transfer (every transfer message of section 6, for that transfer, and DataSegment and ChunkEnd records as stream 0), or the `clipboardFilesRequest` messages of a requester and the `transferCancel` messages that answer them (7.11 step 2) |
| `transferData` | DataSegment and ChunkEnd from the sender; `chunkAcknowledgementBatch` and `chunkRejection` from the receiver; all for the transfer and stream of its `connectionIntent` |
| `presence` | `presenceStatus`, `capabilitiesUpdate`, `clipboardItem`, `clipboardFilesRequest` and the `transferCancel` that answers it, `phoneAlertState`, `phoneAlertSubscription`, `phoneMessage`, `phoneAlertAcknowledgement`, `callStateChanged`, `callCommand`, `callCommandResult` |

- A `control` session becomes bound when its first pairing or transfer message arrives: a pairing attempt with `pairingRequest`; a transfer with `transferOffer`, `entryRestart`, `transferResumeRequest` or `transferCancel` from the sender. A message for another transfer, or of the other kind, is `unexpectedMessage` from then on. The session closes when its transfer or attempt ends.
- Every message has one direction (section 6). A message from the wrong side is `unexpectedMessage`.
- A message that refers to a transfer that this device never knew, no longer remembers, or holds only for another peer (1.1), is answered as 7.3 step 8 says.
- A `control` session from an unknown device that is not bound within 10 seconds after the `deviceHello` exchange is closed (4.3).

## 5. Record layer

After the handshake, every Noise transport message is sent as a 2-byte length followed by the ciphertext, 17 to 65,535 bytes: at least the record type byte plus the 16-byte tag. The plaintext (1 to 65,519 bytes) is one record:

| Record type (byte 0) | Name | Body |
|---|---|---|
| `0x01` | ControlMessage | UTF-8 JSON, 2 to 65,518 bytes (1.3) |
| `0x02` | DataSegment | `entryIndex` u32, `chunkIndex` u32, `segmentOffset` u32 (offset inside the chunk), then 1 to 65,506 payload bytes |
| `0x03` | ChunkEnd | `entryIndex` u32, `chunkIndex` u32, `chunkLength` u32, `blake3Digest` 32 bytes: exactly 44 bytes |
| `0x04` | Ping | empty |
| `0x05` | Pong | empty |

Keepalive: each side sends Ping when it has sent nothing for the Ping interval in section 8, and answers Ping with Pong. A session that receives no complete record for the silence timeout in section 8 is dead (7.4). Bytes of an incomplete frame do not count.

The sender checks the plaintext limit of 65,519 bytes before it encrypts, so an oversized record never uses a nonce; handshake payload limits (4.2) are checked the same way.

Transport nonces (Noise revision 34, section 5.1). Each direction's cipher state counts nonces from 0 and never uses 2^64 - 1. A side whose next record would need that nonce sends nothing more, and a side that receives a frame after the one with nonce 2^64 - 2 does not decrypt it. In both cases the cipher state refuses with the error kind `nonceExhausted`, named alike in both implementations as the failure kinds of 4.2 are, and the session ends as for `protocolViolation` below: the connection closes with an abort, and a transfer treats it as a lost session that reconnects with fresh keys (7.4). At one record per microsecond this takes more than 500,000 years, so the rule exists for the vectors, and the transfer state machine has no input for it.

These end the session with `protocolViolation`: the connection closes with an abort, and nothing is retried on it (4.2 rule 5):

- a frame shorter than 17 bytes, or one that fails to decrypt;
- an unknown record type, or a body that breaks its layout (a Ping with a body, a ChunkEnd that is not 44 bytes, a DataSegment without payload);
- a ControlMessage that fails the structure step of 1.3;
- a DataSegment or ChunkEnd on a `presence` session, on a session without a transfer, or for an entry that the manifest lists as a directory;
- a DataSegment or ChunkEnd whose `entryIndex` is 10,000,000 or more, because no manifest can list it (section 6 cross-field rule 3);
- a DataSegment whose `segmentOffset` plus payload length passes 8,388,608, or a chunk outside its entry: `chunkIndex` at or above the entry's chunk count, which is `max(1, ceil(sizeBytes / 8388608))`. `sizeBytes` is at most 2^53 - 1, so an entry has at most 2^30 chunks and no valid chunk index is above 2^30 - 1 (file offset 2^53 - 2^23), although the u32 field goes to 2^32 - 1;
- a DataSegment whose `segmentOffset` plus payload length passes its chunk's length derived from the manifest (below), checked for each segment as soon as the entry is listed and before any byte of it is written, so nothing is ever written past an entry's size. The ChunkEnd check below then compares only the total;
- a stream order violation (7 item 5), including a ChunkEnd whose `chunkLength` differs from the bytes received or from the chunk's length derived from the manifest: `min(8388608, sizeBytes - chunkIndex * 8388608)`, or 0 for a zero-byte file, with `sizeBytes` after any entry restart (7.13).

A DataSegment of an entry below 10,000,000 that is not in the receiver's manifest yet is not a violation: the receiver stops reading that stream until the manifest entry arrives (7 item 3). If the manifest completes without that entry, the session ends with `protocolViolation`.

For the transfer, a session that ends with `protocolViolation` is a lost session, as in 7.4: the sender reconnects with backoff. A sender never sends a ChunkEnd whose length differs from the manifest. When it cannot read the expected bytes, it closes that session instead and handles the source as 7.7 says.

## 6. Control messages

Every message has a schema `docs/protocol/schemas/<type>.schema.json` with its exact fields, types, limits and presence rules. The table names each message's direction and purpose. Each field limit is also listed in section 8.

| `type` | Direction | Session (4.9) | Fields |
|---|---|---|---|
| `error` | either | any | `code` (section 9), optional `transferIdentifier`, optional `detail` (1 to 1,024 bytes, for logs only, logged with control characters escaped, never shown in the UI). See 6.2 |
| `deviceHello` | either, the first record of each side (4.3) | any | `deviceName`, `deviceKind`, `platform`, `operatingSystemVersion`, `applicationVersion`, `protocolVersion` (1 to 255), `capabilities`, `maximumParallelStreams` (1 to 4; a version 1 device sends 4). At most 4,096 bytes |
| `pairingRequest` | initiator of the pairing | `control` | optional `pairingToken` (26 base32 characters with zero padding bits, 4.5, QR pairing) |
| `pairingConfirmation` | either | `control` | `sasConfirmed` (boolean) |
| `pairingResult` | either | `control` | `trusted` (boolean), `failureReason` = `busy`, `pairingRejected`, `sasMismatch`, `cancelled` or `pairingTimedOut`, present exactly when `trusted` is false |
| `transferOffer` | sender to receiver | `control` | `transferIdentifier`, `title` (1 to 256 bytes), `itemCount` (1 to 10,000), `items` (1 to 100: `itemIndex`, `displayName`, `itemKind` = `file` or `folder`, optional `sizeBytes`, optional `entryCountEstimate`), optional `totalBytesEstimate`, optional `totalEntryCountEstimate`, `manifestStreaming` (boolean), `clipboardContentKind` = `none`, `image` or `files` (7.11), `sentAtEpochMilliseconds` |
| `transferDecision` | receiver to sender | `control` | `transferIdentifier`, `decision` = `accepted`, `declined`, `busy` or `insufficientStorage`, `trustSender` (boolean), `maximumParallelStreams` (1 to 4), `requiredBytes` and `availableBytes` (present exactly with `insufficientStorage`) |
| `manifestBatch` | sender to receiver | `control` | `transferIdentifier`, `entries` (0 to 500: `entryIndex`, `itemIndex`, `relativePath`, `entryKind` = `file` or `directory`, `sizeBytes`, `modifiedAtEpochMilliseconds`), `manifestComplete` (boolean) |
| `chunkAcknowledgementBatch` | receiver to sender | the stream's session | `transferIdentifier`, `acknowledgements` (1 to 32: `entryIndex`, `chunkIndexRanges`, 1 to 32 `[first, last]` pairs) |
| `chunkRejection` | receiver to sender | the stream's session | `transferIdentifier`, `entryIndex`, `chunkIndex`, `reason` = `digestMismatch` or `writeFailed` |
| `entryEndBatch` | sender to receiver | `control` | `transferIdentifier`, `entries` (1 to 64: `entryIndex`, `sizeBytes`, `chunkCount`, `entryDigest`) |
| `entryCompletionBatch` | receiver to sender | `control` | `transferIdentifier`, `entries` (1 to 64: `entryIndex`, `outcome` = `verified` or `failed`, `errorCode` present exactly with `failed`, optional `savedRelativePath` with `verified` when mapping or a collision changed the name) |
| `entryRestart` | sender to receiver | `control` | `transferIdentifier`, `entryIndex`, `reason` = `sourceChanged` or `entryDigestMismatch`, `restartCount` (1 to 3), `sizeBytes`, `modifiedAtEpochMilliseconds`. See 7.13 |
| `entryRestartRequest` | receiver to sender | `control` | `transferIdentifier`, `entryIndex`, `reason` = `sourceChanged` or `entryDigestMismatch`, `restartCount` (0 to 3, the receiver's current count). See 7.13 |
| `entryUnavailable` | sender to receiver | `control` | `transferIdentifier`, `entryIndex`, `reason` = `sourceDeleted`, `sourceUnreadable` or `sourceChanged`. The receiver deletes the entry's partial data and records it as failed with that code |
| `transferPause` | either | `control` | `transferIdentifier`, `reason` = `userRequested`, `insufficientStorage` or `storageUnavailable`. See 7.12 |
| `transferContinue` | either | `control` | `transferIdentifier`. Lifts the pause that the same side sent. See 7.12 |
| `transferResumeRequest` | sender to receiver | `control` | `transferIdentifier` |
| `resumeState` | receiver to sender | `control` | `transferIdentifier`, `manifestEntryCount`, `completedEntryIndexRanges`, `failedEntryIndexRanges`, `partialEntries` (`entryIndex`, `restartCount`, `verifiedChunkIndexRanges`), `resumeStateComplete` (boolean). See 7.3 |
| `transferCancel` | either | `control`, or `presence` for a clipboard request | `transferIdentifier`, `reason` = `userRequested`, `superseded`, `limitExceeded`, `clipboardItemUnavailable` or `clipboardSyncDisabled` |
| `transferCompleted` | receiver to sender | `control` | `transferIdentifier`, `verifiedEntryCount`, `failedEntryCount`, `receivedBytes` |
| `clipboardItem` | either | `presence` | `clipboardItemIdentifier`, `contentKind` = `text`, `link` or `files`, `createdAtEpochMilliseconds`, `sourceDeviceName`. `text` (at least 1 byte) present exactly with `text` and `link`. `fileItemCount` (1 to 10,000, the top-level items of the copy) and `fileItems` (1 to 20: `displayName`, `itemKind` = `file` or `folder`, `sizeBytes` allowed only for a file) present exactly with `files`. Images travel as clipboard transfers, and the files of a `files` item only on request (7.11) |
| `clipboardFilesRequest` | receiver of a `files` clipboard item to its source | `presence` or `control` | `clipboardItemIdentifier`, `transferIdentifier` (new for each request). Answered by a `transferOffer` or a `transferCancel` with that `transferIdentifier` (7.11 step 2) |
| `presenceStatus` | either | `presence` | `visibility` = `everyone`, `trustedOnly` or `hidden`, optional `batteryPercent` (0 to 100), optional `charging` |
| `callStateChanged` | phone to computer | `presence` | `callIdentifier`, `callState` = `ringing`, `active`, `held`, `ended` or `missed`, optional `phoneNumber` (1 to 256 bytes), optional `contactDisplayName` (1 to 256 bytes), optional `contactPhotoJpegBase64` (a JPEG of at most 32,768 bytes, base64 with padding, at most 43,692 characters), `startedAtEpochMilliseconds` |
| `callCommand` | computer to phone | `presence` | `callIdentifier`, `command` = `answer`, `decline` or `replyWithMessage`, `messageText` (1 to 1,024 bytes) present exactly with `replyWithMessage` |
| `callCommandResult` | phone to computer | `presence` | `callIdentifier`, `command`, `outcome` = `done`, `unsupported` or `failed`, optional `detail` (1 to 1,024 bytes) |
| `phoneAlertState` | phone to computer | `presence` | `callEventsShared` (boolean), `messageEventsShared` (boolean), `callCommandsAllowed` (distinct values from `answer`, `decline` and `replyWithMessage`, empty when none). See 6.1 |
| `phoneAlertSubscription` | computer to phone | `presence` | `enabled` (boolean). See 6.1 |
| `phoneMessage` | phone to computer | `presence` | `messageIdentifier`, `senderAddress` (1 to 256 bytes: the originating address as the network delivered it, a phone number or an alphanumeric sender name), optional `contactDisplayName` (1 to 256 bytes), `messageText` (0 to 16,384 bytes), `textTruncated` (boolean), `receivedAtEpochMilliseconds` (the phone's clock when the message arrived). See 6.1 |
| `phoneAlertAcknowledgement` | computer to phone | `presence` | `alertIdentifier`: the `messageIdentifier` of a `phoneMessage`, or the `callIdentifier` of a `callStateChanged` with `callState` `missed`. See 6.1 |
| `capabilitiesUpdate` | either | `presence` | `capabilities` |

Cross-field rules (part of each message's validity, 1.2):

1. `transferOffer`: `items` holds the first `min(itemCount, 100)` top-level items, and the `itemIndex` of each equals its position (0, 1, 2 ...). The full list of items is visible to the receiver through the manifest. Clipboard offers follow 7.11 step 3, whose violations are declined rather than malformed.
2. `transferDecision`: `trustSender` is true only with `accepted`. `maximumParallelStreams` is at most the receiver's own `deviceHello` value.
3. `manifestBatch`: the entries have consecutive `entryIndex` values in ascending order. `entries` is empty only in a batch with `manifestComplete` true. `itemIndex` is below the offer's `itemCount`. `entryIndex` is below 10,000,000. A directory entry has `sizeBytes` 0. The running sum of file `sizeBytes` stays within 7 item 3; a batch that passes it fails the transfer with `limitExceeded` and is not malformed. `relativePath` is checked by 7.8 for each entry; a path that breaks it fails that entry with `pathRejected` and does not make the batch malformed.
4. Batches: `manifestBatch`, `entryEndBatch`, `entryCompletionBatch` and `resumeState` pages end early when the next element would push the encoded message past the control JSON limit of section 8. A sender never sends a message longer than the limit.
5. `chunkAcknowledgementBatch` and the range arrays of `resumeState`: in each pair, `first` is at most `last`; the pairs of one array are in ascending order and do not overlap or touch. Entry index ranges of `resumeState` do not overlap each other or `partialEntries`.
6. `entryEndBatch`: `chunkCount` equals the chunk count derived from `sizeBytes` (section 5).
7. `clipboardItem`: `fileItems` has at most `fileItemCount` entries.
8. `error`: a malformed `error` is never answered (6.2).

A message that breaks a cross-field rule is malformed, exactly like one that breaks its schema.

### 6.1 Phone alerts

A phone alert is an incoming call or an incoming text message that a phone shows on a trusted computer (D-14, D-73). Here "phone" is the device that announces `callEvents` or `messageEvents`, and "computer" is the device that shows its alerts (the desktop app in v2.0; the Android app shows none). Phone alert messages travel only on `presence` sessions, which exist only between trusted devices (4.3).

1. After the `deviceHello` exchange of a presence session, the phone sends `phoneAlertState`, and again whenever one of its fields changes: a switch for this computer, a permission, or what its API level supports. `callCommandsAllowed` lists the commands it would carry out for this computer now.
2. A computer that shows phone alerts sends `phoneAlertSubscription` after the `deviceHello` exchange to a peer that announces `callEvents` or `messageEvents`, and again whenever its "Phone alerts" setting for that peer changes.
3. The phone sends `callStateChanged` and `phoneMessage` on a session only while the latest `phoneAlertSubscription` received on that session has `enabled` true, and only the kinds that its latest `phoneAlertState` shares. Before the first subscription arrives, it sends neither.
4. A `callCommand` whose command is not in `callCommandsAllowed` is answered with `callCommandResult` `outcome` `unsupported`, and nothing happens on the phone. Otherwise the call decides: `answer` and `decline` need a call of that `callIdentifier` that is `ringing` now; `replyWithMessage` needs a call whose `callStateChanged` the phone has sent on this session, in any state, because a reply often follows a missed call. A command for an unknown `callIdentifier`, or for a call in another state, is answered with `outcome` `failed`, and nothing happens on the phone; `done` means the phone carried the command out. A `callCommand` sent to a device that does not announce `callEvents` is answered with `error` code `callUnsupported`.
5. Identifiers: `callIdentifier` is new for each call and the same in every state of that call; `messageIdentifier` is new for each message. A computer keys calls and messages by the phone's `deviceFingerprint` and the identifier.
6. Acknowledged alerts: a `phoneMessage`, and a `callStateChanged` with `callState` `missed`.
   - The computer answers each with `phoneAlertAcknowledgement` once it has recorded the alert, also when it already held that identifier, in which case it records nothing new.
   - The phone keeps each such alert in memory per computer until it is acknowledged: from the moment the alert happens, when its switch for that kind is on and the last subscription received from that computer was enabled, at most 50 alerts per computer (the oldest is dropped first) and at most 10 minutes each (section 8). The queue is lost when the phone's receiver service stops; it is never written to storage. Turning the switch off, or receiving `enabled` false, drops that computer's queued alerts of the affected kinds.
   - On each new presence session, after `phoneAlertState` and once an enabled subscription has arrived, the phone sends the kept alerts in the order they happened, then live ones.
   - Ringing, active, held and ended states are sent live only, never again.
7. Sizes. The phone cuts `contactDisplayName` to 256 bytes at a character boundary. It cuts a longer `messageText` to 16,384 bytes at a character boundary and sets `textTruncated`. When the encoded `phoneMessage` would still pass the control JSON limit (escapes can make it longer), it cuts `messageText` further, at a character boundary, until it fits, and sets `textTruncated`. A contact photo larger than 32,768 bytes as JPEG is left out.
8. A `phoneMessage` or `callStateChanged` that breaks its schema is malformed (`malformedMessage`, 6.2), and the computer does not acknowledge it.
9. Trust. Phone alerts go only over presence sessions, so only between devices trusted by pairing (4.3). When the phone's user removes the computer from the trusted devices, the phone closes its sessions with that computer and drops the alerts it keeps for it at once (4.3 "Trust changes"); the computer's next session is refused.

### 6.2 The error message

1. A session-level `error` has no `transferIdentifier`. It reports a problem with the session or with one message: `untrustedPeer`, `duplicateSession`, `limitExceeded`, `rateLimited`, `transferNotFound` for a `transferData` session (7.3 step 11), `unsupportedMessageType`, `unexpectedMessage`, `malformedMessage` for a message that belongs to no transfer, `callUnsupported` and `internalError`. Only `untrustedPeer`, `duplicateSession`, `limitExceeded`, `rateLimited` and `transferNotFound` are followed by a close.
2. A transfer `error` has the `transferIdentifier` of a transfer, and it ends that transfer on both sides: as cancelled when the code is `cancelled`, otherwise as failed with that code. The side that sends it ends the transfer when it sends it, and the side that receives it when it arrives. Transfer errors are `transferNotFound`, `transferExpired`, `cancelled`, `limitExceeded` (the manifest passed the entry limit or the total size limit of section 8, 7 item 3, or the peer passed the pause message rate of section 8), `malformedMessage` and `internalError`, and the failure code of an ended transfer that a late message asks about (7.3 step 8).
3. A malformed message that carries a readable `transferIdentifier` of a transfer bound to the session fails that transfer: the receiver answers with a transfer `error` code `malformedMessage`. Any other malformed message gets a session-level `error` code `malformedMessage` and is ignored.
4. A side never answers an `error` with an `error`. A malformed `error`, an unknown `code` included, is handled as code `internalError`, with its `transferIdentifier` when one is readable.

## 7. Transfer semantics

1. Offer. The sender opens a `control` session and sends `transferOffer`. The receiver answers `transferDecision`. Trusted senders can be accepted automatically when the receiver's setting allows it; otherwise the receiver's user decides, and the sender waits until the decision arrives or its own user cancels. The receiver answers `busy` when it cannot take the transfer now by its own policy, for example while it already shows a decision for another offer from the same sender. When the known total size does not fit (7.6), the decision is `insufficientStorage`. Offers from unknown devices count toward the rate limit of section 8; an offer over the limit is answered with `error` code `rateLimited`, then the session closes. Clipboard transfers are decided by 7.11. Any decision other than `accepted` ends the transfer on both sides as failed: with `transferDeclined` for `declined`, `busy` for `busy`, and `insufficientStorage` for `insufficientStorage`.
2. Streams and trust. An offer from an unknown device shows the SAS of its `control` session (4.4) on both devices: the receiver on the incoming request, the sender while it waits for the decision (D-28). The receiver sets `trustSender` true only when its user chose "Trust this device" on that request. With `trustSender` true, the receiver stores the sender as trusted from an incoming offer when it sends the decision. Such a device may send transfers and use more streams; it gets no presence session, so no clipboard items, presence status or phone alerts, until the two devices pair (4.3, 4.8). The receiver's decision offers 1 stream when the sender is not trusted and `trustSender` is false, because such a sender may not open `transferData` sessions (4.3). The agreed maximum is `min(sender's deviceHello maximum, decision maximum)` streams. The control session carries data as stream 0, and every further stream is a `transferData` session with `streamIndex` 1 to 3. The sender starts with two streams, or one when the agreed maximum is 1, and adds more only by the growth rule of 7.10. The receiver accepts any number of streams up to the agreed maximum and does not take part in the rule.
3. Manifest. The sender walks the selected items and sends `manifestBatch` messages while it walks, from entry index 0 upward. Sending of chunks starts before the walk is finished, but the sender starts a chunk of an entry only after it has sent the batch that lists the entry. `manifestComplete: true` marks the last batch. The receiver journals each batch in one transaction before it acts on it. A batch whose first `entryIndex` is above the next expected index is malformed. Entries below it are repeats and are ignored. The receiver creates missing parent directories of an entry (7.8). The sum of `sizeBytes` of all file entries of the transfer, with the sizes of restarted entries replaced by their new sizes (7.13), stays at or below 2^53 - 1, computed with checked arithmetic (1.1). A `manifestBatch` or `entryRestart` that would pass it makes the receiver fail the transfer with a transfer `error` code `limitExceeded` (6.2). A sender whose walk would pass it fails the transfer with that code too and sends the same `error`.
4. Chunks. Files are split into chunks of 8,388,608 bytes. The last chunk may be shorter. A zero-byte file has one chunk of length 0, sent as a ChunkEnd without DataSegments, whose digest is BLAKE3 of empty input. Offsets are 64-bit: `chunkIndex * 8388608` no longer fits in 32 bits from chunk index 512.
5. Stream order and window. All segments of a chunk and its ChunkEnd travel on the same stream, in order. A stream carries one chunk at a time: the chunk's DataSegments, the first with `segmentOffset` 0 and each next one starting where the previous one ended, then its ChunkEnd with `chunkLength` equal to the bytes sent, before the first DataSegment of the next chunk. Control records may come in between. A receiver that sees anything else on a stream ends the session with `protocolViolation`. The sender spreads chunks over streams and sends small files back to back without waiting. It starts a chunk on a stream only while that stream's unacknowledged data, plus the new chunk, stays within the window of section 8 (32 MiB and 64 chunks). A chunk counts as unacknowledged from its first record until an acknowledgement names it. With four streams, at most 128 MiB of a transfer is unacknowledged. The sender keeps no chunk data in memory for re-sending: a chunk sent again is read from the source again.
6. Receiving. The receiver hashes segments as they arrive and writes them at offset `chunkIndex * 8388608 + segmentOffset` into the entry's `.wdtpart` file. At ChunkEnd it checks the BLAKE3 digest and acknowledges verified chunks as 7.1 requires. A digest that differs is answered with `chunkRejection` `digestMismatch` on the stream's session, and the sender sends the chunk again. A write that fails for a reason that 7.6 does not classify is answered with `chunkRejection` `writeFailed`. Chunks of an entry that already has an outcome are discarded without writing and acknowledged in the stream's batch. Only the receiver counts failures, per chunk and per kind, in memory: a count is not journaled. A digest count is cleared when the chunk is verified; a write count only when the chunk's verification is committed (7.1), because a flush or commit can still fail after the digest matched. Both are cleared when the entry restarts or gets an outcome, and write counts also when a storage pause is lifted. A restart of the receiver process clears every count. The first two failures of a kind get a `chunkRejection`. The third digest failure fails the entry with `digestMismatch`: the receiver deletes the `.wdtpart` file, records the outcome, reports it in `entryCompletionBatch`, and acknowledges the chunk like any chunk of an entry with an outcome. The third write failure pauses the transfer with `storageUnavailable` (7.6 step 5). The sender does not count; it sends a rejected chunk again and learns the entry's outcome from `entryCompletionBatch`.
7. Entry end. When every chunk of a file has been acknowledged, so that every chunk digest is in its journal (7.2 step 1), the sender reports the entry digest in `entryEndBatch`. The receiver publishes the file under its final name only as 7.2 allows.
8. Directories. Directory entries are created when their manifest entry arrives and count as verified once created.
9. Completion. When the manifest is complete and every entry has an outcome in `entryCompletionBatch`, the receiver sends `transferCompleted`, with `receivedBytes` the sum of `sizeBytes` of the verified file entries. Both sides end the transfer as completed: the receiver when it sends it, the sender when it arrives. Failed entries do not fail the transfer (I6: "completed with failed items").
10. Pause, continue and resume: 7.12 and 7.3.
11. Cancel. Either side sends `transferCancel` with a reason. The receiver ends the transfer as cancelled when it sends or receives a cancel, unless the transfer has already ended, and deletes the transfer's `.wdtpart` files; published entries stay. The sender ends it when the receiver's answer arrives. The races and the answers are in 7.5.

### 7.1 Durability and acknowledgement

Before a chunk appears in `chunkAcknowledgementBatch`, the receiver has:

1. written all bytes of the chunk to the `.wdtpart` file,
2. flushed that file to stable storage (`fsync`, `FileChannel.force`, `FileDescriptor.sync` or `FlushFileBuffers`),
3. committed a journal transaction that marks the chunk verified, with its digest.

Steps 2 and 3 cover all chunks of one acknowledgement batch at once. The journal is SQLite in WAL mode with `synchronous=FULL`, so a committed transaction survives a power loss. A chunk that was not acknowledged may be lost in a crash; the sender sends it again.

Acknowledgement batches (D-64):

1. The receiver keeps one open batch per stream: the chunks verified on that stream and not yet acknowledged. A chunk that 7.5 step 2 acknowledges again, or that item 6 of section 7 discards for an entry with an outcome, joins the batch of the stream that carried it.
2. The batch closes at the first of these: it holds at least 16 MiB (16,777,216 bytes) of chunk data, it holds 32 chunks, 250 ms have passed since its first chunk was verified, or the stream ends or fails. A pause or cancel of the transfer closes the batches of all its streams.
3. Closing a batch: flush each `.wdtpart` file that received data in the batch, once; commit one journal transaction for all chunks of the batch; then send one `chunkAcknowledgementBatch` with them on the session of that stream. When that session has already failed, the batch is still flushed and committed. Its chunks are then acknowledged when the sender sends them again on another stream (7.4 step 5, 7.5 step 2), or reported in `resumeState` (7.3).
4. A flush or commit that fails is classified by 7.6. When 7.6 does not apply, each chunk of the batch is answered with `chunkRejection` `writeFailed`, and the journal marks none of them.
5. A receiver crash loses the chunks that no committed transaction marks verified: per stream the open batch and a batch whose flush or commit has not finished. An open batch closes at the first chunk that brings it to 16 MiB or more, so it holds at most 32 chunks and less than 24 MiB (16 MiB plus one chunk of up to 8 MiB). Both batches together are unacknowledged data, so they never exceed the sender's window (7 item 5): 32 MiB and 64 chunks per stream, 128 MiB with four streams. That is also the most data re-sent after any fault.

The sender keeps its own journal: the offer, the decision, the manifest with the identity of each source (path or content URI, size, modification time, file identity where the platform has one), the acknowledged chunks with their digests, entry restarts (7.13) and entry outcomes. It is enough to resume after the sender restarts.

### 7.2 Entry completion

1. `entryDigest` is BLAKE3 of the concatenation of the entry's 32-byte chunk digests in chunk index order. Chunks of one entry may travel on different streams and finish out of order, so neither side hashes the file as one sequence. Each side keeps the chunk digests by chunk index in its journal: the sender those of acknowledged chunks, the receiver those of verified chunks. Each side computes the entry digest from the journal when the entry's last chunk is done. No file data is buffered for reordering, and no list of digests is held in memory. A chunk that `resumeState` reports verified, but whose digest the sender has not journaled, is read and hashed again by the sender without being sent.
2. The receiver publishes a file only when every chunk is verified, the chunk count and size match `entryEndBatch`, and the two entry digests are equal.
3. Publishing: flush the file; reserve the final name with an exclusive create; move the `.wdtpart` file onto the reservation (rename on file systems, `IS_PENDING` set to 0 on Android MediaStore, `renameDocument` with the Storage Access Framework); flush the directory where the platform supports it; set the modification time (a failure here is not an error); commit the journal; then report `verified` in `entryCompletionBatch`.
4. When the entry digests differ for the first time, the receiver keeps the file unpublished and sends `entryRestartRequest` with `entryDigestMismatch` (7.13). A second mismatch for the same entry makes it `failed` with `entryDigestMismatch`, without a request.

### 7.3 Reconnect and resume

1. The sender owns reconnection. It reconnects after a session error, a timeout from 7.4, a network change notice, a wake from sleep, or an entry restart (7.13).
2. Backoff: 1 second, doubling up to 30 seconds, with ±20% random jitter. It resets after a session has stayed up for 60 seconds. A network change notice triggers an attempt at once, and so does an entry restart.
3. Address order: the address that last worked, then the addresses discovery currently reports for the receiver's fingerprint, then a manual address.
4. Timed window. After 15 minutes of timed attempts (D-35 point 5), the transfer waits for the device. It tries again as soon as discovery sees the receiver or the user asks. The window is fixed, not a setting.
5. Retention (D-35 points 1 to 3). The receiver keeps the journal and the `.wdtpart` files of an unfinished transfer until the transfer has had 15 minutes of retention time. Retention time runs on the uptime clock (7.14) only while all three hold: the receiver process runs, the device is awake, and no session with the sender for that transfer is open. The receiver adds the consumed retention time to the journal at least every 60 seconds and when it stops. When retention time reaches 15 minutes, the receiver deletes the transfer's `.wdtpart` files and journal entries and records the outcome `failed` with `transferExpired`. A transfer that expired while the receiver was not running is cleaned up at the next start, once its retention time has elapsed. The period is fixed, not a setting.
6. Resume exchange. Before the sender has received a decision, it reconnects by sending the same `transferOffer` again. After `accepted`, it sends its pending `entryRestart` messages (7.13), then `transferResumeRequest`, as the first messages for the transfer on the new control session. A side with a pause in force sends `transferPause` again (7.12): the sender right after `transferResumeRequest`, the receiver before its first `resumeState` page. The sender opens no `transferData` session and starts no chunk before it has the last `resumeState` page.
7. Newest wins: when a new `control` session becomes bound to a transfer, or a `transferData` session arrives for it, while sessions of that transfer from the same peer remain, the receiver closes those older sessions first and ignores everything that arrives on them afterwards. The limits in section 8 count only the sessions that remain.
8. Answers about a transfer. A receiver answers a `transferResumeRequest`, a repeated `transferOffer` (7.5 step 1) or a `transferCancel` (7.5) from its journal and its outcome records, looked up by (the session's peer fingerprint, `transferIdentifier`) (1.1):
   - decided with `declined`, `busy` or `insufficientStorage`: an offer gets the same `transferDecision` again; any other message gets `error` with the failure code (`transferDeclined`, `busy` or `insufficientStorage`) and the `transferIdentifier`;
   - accepted and unfinished: `resumeState` (step 9), or for an offer the stored decision;
   - completed: `transferCompleted` again;
   - cancelled: `error` code `cancelled` with the `transferIdentifier`, or `transferCancel` with the stored reason when the message was a `transferCancel`;
   - failed after it was accepted, expired included: `error` with the failure code and the `transferIdentifier`;
   - unknown, because the outcome record is gone, never existed, or belongs to another peer: a `transferResumeRequest` or `transferCancel` gets `error` code `transferNotFound` with the `transferIdentifier`; a `transferOffer` is a new offer of this peer. Nothing in the answer reveals whether another peer has a transfer with that identifier.
9. `resumeState` is authoritative. Before answering, the receiver checks each partial entry: the `.wdtpart` file exists and is long enough, and its last verified chunk still has the recorded digest. Verified means committed: bytes of a chunk whose verification was never committed, for example because of a crash, are neither checked nor a reason to lose the entry; the chunk is simply missing from `resumeState`, sent again and written over them. An entry that fails the check loses its progress locally, keeps its restart count, and is traced as `entryRestarted` with reason `partialDataLost` (7.15); no message is sent for it. Then:
   - `manifestEntryCount` is the number of manifest entries the receiver has journaled (entries 0 to `manifestEntryCount` - 1);
   - `completedEntryIndexRanges` and `failedEntryIndexRanges` list the entries with an outcome;
   - `partialEntries` lists every entry without an outcome that has a verified chunk or a restart count above 0, with that count and its verified chunk ranges. An entry whose chunks are all verified but that is not published yet is listed here;
   - when the message, with `resumeStateComplete` true, would pass the control JSON limit, the receiver sends it as several pages in ascending entry order. Each page repeats `transferIdentifier` and `manifestEntryCount` and has all three arrays, empty where it holds nothing of that kind; only the last page has `resumeStateComplete` true. The sender takes the union of the pages and acts only after the last page;
   - paging: the elements are the pairs of `completedEntryIndexRanges`, the pairs of `failedEntryIndexRanges` and the objects of `partialEntries`, in ascending order of their first entry index (they never overlap, section 6 cross-field rule 5). A range is never split. The receiver puts the next element into the array of its kind on the current page while the page, measured with `resumeStateComplete` false in the compact encoding of 7.14 ("Message size"), stays within the limit; the element that would pass it starts the next page. A partial entry that does not fit on an empty page keeps the longest prefix of its `verifiedChunkIndexRanges` that fits; the chunks it leaves out are sent again, and the receiver acknowledges them without writing (7.5 step 2). A conforming sender never causes this: its schedule (7.14) sends missing chunks first, so the gaps in one entry stay below its unacknowledged chunks (256 with four streams), while a page holds more than 2,000 ranges;
   - after the last page, the receiver sends again each `entryRestartRequest` that is still pending (7.13).
10. After the last page, the sender: makes the reported verified chunks exactly its set of acknowledged chunks, so that chunks the receiver lost (step 9, 7.6 step 4) are sent again; sends the manifest batches from `manifestEntryCount` onward that it has already listed; sends `entryEndBatch` for every entry whose chunks are all reported verified and that has no outcome; then sends the remaining chunks, starting the stream rule of 7.10 again.
11. A `transferData` session for a transfer that the receiver does not know as unfinished under the initiator's fingerprint, or with a `streamIndex` at or above the agreed maximum, is answered with `error` code `transferNotFound` or `limitExceeded` without a `transferIdentifier`, then closed.

### 7.4 Dead sessions and streams

1. Ping intervals and silence timeouts are in section 8. Any record, including Ping and Pong, counts as a sign of life.
2. A write that has not completed after the write stall timeout means the session is dead.
3. TCP keepalive is enabled on every socket. The application Ping is authoritative.
4. A network change notice (Android `NetworkCallback`, Linux netlink, Windows `NotifyIpInterfaceChange`) closes sessions on the lost network at once.
5. Losing a data stream never fails the transfer. Its unacknowledged chunks move to other streams, and the stream reopens with the backoff from 7.3. A data stream without progress for the stall time in section 8, while other streams progress, is closed and reopened. The third such close in a row, with no acknowledgement on that stream in between, leaves the stream closed for the rest of the run (7.14), so a receiver that never acknowledges on a stream costs at most three windows of it between two acknowledgements on it.
6. Losing the control stream closes the data streams of that transfer. The sender reconnects and resumes.

### 7.5 Idempotency and races

1. Repeated offer. A `transferOffer` with a known `transferIdentifier` gets the stored decision for 7 days by wall clock (outcome records, D-35 point 4 and D-76). The user is never asked twice. While the user has not decided yet, the repeat waits for that decision. A repeated offer of an accepted transfer that has ended gets the answer of 7.3 step 8.
2. A chunk that is already verified with the same digest is acknowledged again and not written. With a different digest, the receiver treats the source as changed and sends `entryRestartRequest` with `sourceChanged` (7.13).
3. Acknowledgement batches are sets of ranges. Repeated or reordered batches change nothing.
4. `entryEndBatch`, `entryCompletionBatch`, `transferCompleted`, `transferPause`, `transferContinue` and `entryRestart` may arrive more than once. Repeats change nothing.
5. Cancel answers. The receiver answers every `transferCancel` from the sender:
   - transfer not ended: `transferCancel` with the same reason, and it ends the transfer as cancelled;
   - already ended: as 7.3 step 8 says (`transferCompleted`, `transferCancel`, or `error` with the failure code).
   The sender never answers a `transferCancel`. A `transferCancel` from the receiver ends the transfer on the sender as cancelled.
6. Sender cancel. A sender that cancels sends `transferCancel` and waits for the answer. It ends the transfer as cancelled when `transferCancel` arrives, as completed when `transferCompleted` arrives (the receiver had finished before the cancel reached it), as failed with the code when an `error` with the transfer's identifier arrives, and as cancelled when that code is `cancelled` or `transferNotFound`. Without a session, it reconnects as 7.3 says and sends `transferCancel` as the first message for the transfer. If no answer arrives before its timed window (7.3 step 4) ends, it ends the transfer as cancelled.
7. Receiver cancel. A receiver that cancels sends `transferCancel` if a session is open and ends the transfer as cancelled at once. Without a session, the sender learns it from the answer to its next message (7.3 step 8).
8. Crossing cancels: each side receives the other's `transferCancel` and both end as cancelled.
9. The two sides record different terminal states in two cases only. First, a sender cancels while it cannot reach the receiver, and does not reach it within its timed window. The sender records cancelled; the receiver later records failed with `transferExpired` (7.3 step 5). Neither keeps partial data. This is the outage bound of D-35 point 7. Second, the receiver announces an outcome that its journal did not record: its `transferEnded` commit returned `failed`, or failed for storage through every retry, or its user stopped the retries (7.14 `ending`). The sender keeps the announced outcome; the receiver's next run derives its outcome from the journal (7.14, `started` with records), which can differ unless every entry already had an outcome (7.15).
10. Outcome records (D-35 point 4, amended by D-76): for each transfer, keyed by (peer fingerprint, transfer identifier), the receiver keeps the transfer identifier, the peer fingerprint, the decision (`accepted`, `declined`, `busy` or `insufficientStorage`) and the terminal outcome (completed, cancelled with its reason, or failed with its code, `transferExpired` included), with no file data, for 7 days by wall clock. A wall clock jump only moves the deletion of these records.

### 7.6 Storage problems on the receiver

1. At the decision. When `totalBytesEstimate` is known and free space is below it plus the reserve in section 8, the decision is `insufficientStorage`, with `requiredBytes` = `totalBytesEstimate` + reserve and `availableBytes` = the free space measured. Both sides end the transfer as failed with `insufficientStorage`.
2. Pre-allocation. At the start of each file entry, the receiver pre-allocates the `.wdtpart` file to `sizeBytes` where the platform allows it: `posix_fallocate` on Linux and on Android API 21+, `SetEndOfFile` on Windows, `RandomAccessFile.setLength` on Android API 19 and 20. A file size limit (`EFBIG`, for example on FAT32, or a size above the file system's maximum file size) fails that entry only: the receiver reports it in `entryCompletionBatch` as `failed` with `fileTooLargeForDestination`, traces `entryFailed` (7.15), and discards the entry's chunks (section 7 item 6). A space error pauses the transfer as in step 3.
3. Full storage at any time (`ENOSPC`, `EDQUOT`, `ERROR_DISK_FULL`), during a write, a flush, a pre-allocation or a journal commit:
   - the receiver sends `transferPause` with reason `insufficientStorage` (7.12);
   - from then on, until it continues, it discards incoming chunk data without writing or acknowledging it;
   - it checks free space at the interval in section 8 and traces each check as `storageChecked`;
   - when free space covers the bytes still to be allocated plus the reserve, it sends `transferContinue`. The bytes still to be allocated are, for each listed file entry without an outcome, its size minus the space its `.wdtpart` file already holds: its verified chunks, or its whole size after a pre-allocation that reserves space;
   - data sent again because of the pause is at most the sender's windows (7 item 5): 32 MiB per stream, 128 MiB with four streams, within the bound of I3.
4. Lost storage (removed card, unmounted volume, read-only file system, I/O errors, a deleted save folder that cannot be recreated, revoked access) pauses the transfer with reason `storageUnavailable`, and incoming chunk data is discarded as in step 3. When the storage returns, the receiver checks the partial entries as 7.3 step 9 does. If no entry lost progress, it sends `transferContinue`. If some did, it closes all sessions of the transfer instead and lifts its pause, so the sender resumes and `resumeState` reports the actual state.
5. A chunk write that fails as `writeFailed` three times for the same chunk (section 8) is treated as lost storage (step 4).
6. A destination that supports only sequential writes receives into app-private staging, and the file is copied there at entry completion. Free-space checks then cover both places.

### 7.7 Source problems on the sender

1. When listing an entry, the sender records its size, modification time and, where the platform has one, its file identity.
2. Before reading each chunk and after reading the last one, the sender compares these with the open file. A change restarts the entry with `sourceChanged` and the new size and modification time (7.13). After three restarts, a further change makes the sender send `entryUnavailable` with `sourceChanged`.
3. Read errors are retried three times within 10 seconds. Then the entry gets `entryUnavailable` with `sourceUnreadable`, or `sourceDeleted` when the file is gone.
4. When walking folders, the sender never follows links to directories and never opens FIFOs, sockets or device files. It shows skipped items to its user. A link the user selected directly is resolved once.
5. File names that are not valid UTF-8 (possible on Linux) are sent with each invalid byte replaced by U+FFFD, plus `~` and the first 8 hex characters of BLAKE3 of the original name bytes before the extension (7.9). Every rewritten name gets this tag, also a short one, and only this one. A rewritten name longer than 255 UTF-8 bytes is shortened as the length rule of 7.9 says, with one change: the stem loses code points in front of the existing tag, and no second tag is added. The result passes 7.8.

### 7.8 Path validation (security)

These rules protect the receiver. A violation rejects the entry with `pathRejected` and is logged as hostile input.

- Forward slashes separate components. Each component is 1 to 255 bytes of UTF-8. The whole path is at most 4,096 bytes and at most 128 components deep.
- Reject empty components, `.` and `..`, a leading slash, and NUL.
- The receiver maps the name (7.9) and builds the path inside the chosen save folder one component at a time. It never follows symbolic links, junctions or other reparse points, and a component that exists as one is rejected with `pathRejected`.
- No check-then-use. On Linux and Windows every component, the parent directories that 7 item 3 creates included, is created and opened relative to the open handle of its parent directory, starting from a handle of the save folder, so a link that appears between a check and a use cannot redirect a write. Android cannot do this and follows the next bullet instead.
  - Linux: `openat` and `mkdirat` relative to the parent handle, with `O_NOFOLLOW`, and `O_DIRECTORY` for directories; the final name is reserved with `O_CREAT` and `O_EXCL`;
  - Windows: `CreateFileW` with `FILE_FLAG_OPEN_REPARSE_POINT` (and `FILE_FLAG_BACKUP_SEMANTICS` for directories); a handle whose attributes include `FILE_ATTRIBUTE_REPARSE_POINT` is closed and the entry rejected; the final name is reserved with `CREATE_NEW`.
- Android (D-76 status note of 2026-12-22). The public `android.system.Os` API (API 21) has no `openat`, `mkdirat` or `fstatat` and no public `O_DIRECTORY`, and API 19 has no `Os` class, so the relative chain above cannot be built. It is not needed: no link can exist on Android shared storage, because the emulated storage refuses to create one (the `sdcard` FUSE daemon on API 19, `sdcardfs`, the MediaProvider FUSE daemon on API 30 to 37) and vfat and exFAT cards have none (`docs/research/protocol-decoding-and-storage.md` part b). App-private folders are written only by WDT. The write path is:
  - through `java.io.File`: the receiver creates each directory itself, and before each create, of a directory or of the final file, checks that the canonical path of the parent equals the expected path inside the save folder, as defense in depth; a difference rejects the entry with `pathRejected`. From API 21 it also calls `Os.lstat` on each existing component and rejects a link (`S_ISLNK`), and reserves the final name with `Os.open` and the flags `O_CREAT`, `O_EXCL`, `O_WRONLY` and `O_NOFOLLOW`. On API 19 it reserves the final name with `File.createNewFile()`, which fails when the name exists. `O_DIRECTORY` is never hard-coded, because its value differs by architecture;
  - through MediaStore or the Storage Access Framework: both address documents by identifier. The receiver applies the component rules of this section and 7.9 to every name before it calls the provider, then writes through the descriptor that `ContentResolver.openFileDescriptor` returns. A MediaStore item is inserted with `IS_PENDING` 1, which is cleared only after verification;
  - by API level: API 19 (legacy flavor only) uses `java.io.File`; API 21 to 28 use `java.io.File` or a Storage Access Framework tree; API 29 to 37 use MediaStore with `IS_PENDING` or a Storage Access Framework tree. Storage Access Framework tree operations (`ACTION_OPEN_DOCUMENT_TREE`, `DocumentsContract.createDocument`) start at API 21, so the legacy flavor on API 19 writes through `java.io.File`. ANDROID_PLATFORM_MATRIX.md (Storage) carries the calls per level.
- The same component rules apply to every `displayName` of `transferOffer` and `clipboardItem`, where a violation makes the message malformed (the schemas express them).

### 7.9 Receiver name mapping

A valid name on one system can be invalid on another. The receiver maps each component for its destination before joining the path, records the mapping in the journal, and shows the original and the saved name in the transfer details. Mapping is deterministic.

| Destination profile | Applies to | Rules |
|---|---|---|
| `posix` | Linux file systems other than FAT, exFAT and NTFS | Replace with `_` the control characters U+0001 to U+001F and U+007F, and the bidirectional and invisible format characters U+200E, U+200F, U+202A to U+202E and U+2066 to U+2069, so that `invoice<U+202E>fdp.exe` cannot pose as a PDF |
| `windowsCompatible` | Windows; Android shared and removable storage; FAT, exFAT and NTFS volumes on Linux | In this order: (1) the `posix` rule; (2) replace `<`, `>`, `:`, `"`, backslash, the vertical bar, `?` and `*` with `_`; (3) replace each dot or space at the end of the component with `_`; (4) reserved names: the device name is the text before the first dot, without its trailing spaces; when it equals, ignoring ASCII case only (`A` to `Z` against `a` to `z`, so the dotless `ı` never matches `I`), `CON`, `PRN`, `AUX`, `NUL`, `CONIN$`, `CONOUT$`, `COM1` to `COM9`, `LPT1` to `LPT9`, or `COM` or `LPT` followed by `¹`, `²` or `³` (U+00B9, U+00B2, U+00B3), insert `_` right after it, so `CON.txt` becomes `CON_.txt`, `CON .txt` becomes `CON_ .txt`, `aux.tar.gz` becomes `aux_.tar.gz` and `con` becomes `con_`. This test uses the first dot, as Windows does for device names; the extension below uses the last. Collisions compare names case-insensitively, as defined below |

- Extension and stem. The extension of a file's component is the text from its last dot to its end, when that dot is neither the first nor the last character and the text has at most 16 code points, the dot included: `a.tar.gz` has `.gz`, while `.bashrc`, `name.` and `a.` followed by 16 or more characters have none. A directory has no extension. The stem is the component without its extension.
- Reach. 7.8 rejects a received component longer than 255 UTF-8 bytes before any mapping, so the length rule is defense in depth. Only one profile step lengthens a name: the `_` after a reserved name (+1 byte and +1 UTF-16 code unit), so `CON.` followed by 251 ASCII characters becomes 256 bytes and 256 code units. Every other replacement writes `_` for a character of at least the same length: a control character, a forbidden ASCII character, a trailing dot or space (1 byte, 1 code unit each), or a bidirectional or invisible character (3 bytes, 1 code unit). Collision suffixes have their own rule below.
- Destination limit. It depends on the receiving platform, not on the profile: 255 UTF-8 bytes on Linux and Android, whatever the file system, because the kernel's `NAME_MAX` counts bytes, and a name never has more UTF-16 code units than UTF-8 bytes, so the 255 UTF-16 code units of FAT, exFAT and NTFS mounts are met as well; 255 UTF-16 code units on Windows.
- A component longer than the destination limit keeps its extension, shortens the stem at a code point boundary and appends to the stem `~` plus the first 8 hex characters of BLAKE3 of the original component: its UTF-8 bytes as received, before the profile rules.
- On Windows the receiver uses extended-length paths internally. The transfer details warn about final paths longer than 259 characters, because some programs cannot open them.
- The profile rules run first, then the length rule, then the collision rule.
- Case-insensitive comparison (`windowsCompatible` collisions only): both names are compared after Unicode simple case folding, the statuses C and S of `CaseFolding.txt` of Unicode 16.0, code point by code point and without normalization. Full folding is not used, so `ß` and `ss` stay different, as on NTFS. Both implementations ship this table and never call the runtime's case functions, whose Unicode version differs between Android API 19 and 37. `posix` compares exactly.
- Order with 7.8 for the last component: the receiver tries the mapped name, then each name with a suffix, in turn. For each, a name that exists as a link, junction or reparse point, as the destination resolves it, rejects the entry with `pathRejected` (7.8); a name that exists as anything else moves on to the next suffix; a free name is reserved with the exclusive create of 7.2 step 3. An exclusive create that fails because the name exists is handled as a name that exists, checked as above, so a file system whose own case rules differ from this table still never replaces a file or follows a link.
- Collisions after mapping get ` (1)`, ` (2)` and so on at the end of the stem, before the extension: `a.tar.gz` becomes `a.tar (1).gz`, `.bashrc` becomes `.bashrc (1)`, and a directory `v1.2` becomes `v1.2 (1)`. The stem of a component that the length rule shortened ends with its `~` tag. When the suffix would make the component longer than the destination limit, the stem loses code points from its end, in front of a `~` tag, until it fits. That always succeeds, because an extension has at most 16 code points (64 UTF-8 bytes) and the suffix and the tag are short: `a.` followed by 253 `x` (255 bytes, no extension) becomes `a.` followed by 249 `x` and ` (1)`. An existing file is never replaced.
- Directories of one transfer that collide after mapping under the same parent (with `windowsCompatible`, names that differ only by case) are not merged: the directory with the lower entry index keeps the mapped name, the other gets ` (1)`, ` (2)` and so on, and every entry below a renamed directory follows its mapped name. The journal records the mapping per directory, so a resume maps the same way.

### 7.10 Stream count

Only the sender decides how many streams carry a transfer. The count runs from two, or the agreed maximum when that is lower, up to the agreed maximum (7 item 2). The transfer state machine applies this rule on the monotonic clock (D-64):

1. Measuring windows last 4 seconds (section 8). A window counts only if all of these hold for its whole length: the sender had a chunk ready that no stream had started, no stream was opened, closed or lost, and the transfer was neither paused nor reconnecting. A window that does not count is discarded, and the next one starts.
2. The rate of a window is the number of DataSegment payload bytes written to the sockets of all streams during the window, divided by its length. The state machine counts them from its `dataWritten` inputs (7.14).
3. After every change of the stream count, the start included, the first counted window only lets the streams settle. The second counted window gives the rate of that count.
4. When the rate R of the current count is known and the count is below the agreed maximum, the sender opens one more stream. If the rate of the new count is at least 1.15 times R, the stream stays and this step repeats. Otherwise, the sender gives the newest stream no new chunks, closes it gracefully after its last acknowledgement, and opens no more streams. The receiver treats that close as the normal end of the stream (7.1).
5. A reconnect of the control session (7.3) and a continue after a pause (7.12) start the rule again from two streams, or from the streams still open after the pause when more are. When a lost data stream reopens (7.4 step 5), the rule does not restart; only the current window is discarded. A refused `transferData` session (4.7) ends growth until the next reconnect.

The 4-second window, the 15 percent threshold and the 16 MiB batch of 7.1 are the version 1 values. They are local policies: the receiver accepts any stream count up to the agreed maximum and any acknowledgement timing, so no peer's correctness depends on the other's values. Experiments E2 and E3 and checkpoint H1 may change them through a status note on D-64 and new reliability vectors, keeping the window at twice the batch, without a change of the protocol version.

### 7.11 Clipboard transfers

A transfer whose `clipboardContentKind` is `image` or `files` carries clipboard content (D-15, D-68, D-71). Sections 7 to 7.10 and 7.12 to 7.15 apply, with these rules. A transfer with `none` is an ordinary transfer.

1. Start. An `image` transfer is pushed: the device where the image was copied sends it to each device that gets its text items, with the clipboard item identifier as `transferIdentifier`. A `files` transfer is pulled: the device where the files were copied (the source) only sends a `clipboardItem` with `contentKind` `files`. It starts the transfer when a device that received that item (the requester) asks for it with `clipboardFilesRequest`, and uses the request's `transferIdentifier`. The requester chooses a new `transferIdentifier` for each request. Both kinds are keyed by (peer fingerprint, `transferIdentifier`) like every transfer (1.1): an `image` identifier is the same for every receiver, and a request identifier is chosen by the requester, so neither identifies a transfer without the peer.
2. Request. The requester sends `clipboardFilesRequest` on the session that carries its clipboard items with the source (the presence session, ARCHITECTURE.md section 4), or on a `control` session that it opens when no session is open; such a `control` session carries nothing else and closes after the answer or the request timeout. The source runs these checks in order. At the first that fails, it sends `transferCancel` with the request's `transferIdentifier` and the reason given, on the session that carried the request:
   1. the requester is trusted by pairing (4.3), the source would send it a text clipboard item now, and `clipboardItemIdentifier` names a file copy made on the source that is still in its clipboard history; otherwise `clipboardItemUnavailable`;
   2. the source's clipboard sync and its setting "Sync copied files" are on; otherwise `clipboardSyncDisabled`;
   3. every top-level location of the copy can still be sent (D-67 point 4); otherwise `clipboardItemUnavailable`;
   4. the walk (7.7 item 4) ends within the `files` limits of section 8, with every size known; otherwise `limitExceeded`.

   The source runs at most one walk per requester at a time: a newer request from the same requester stops the running walk, whose request gets `transferCancel` with reason `superseded`. It serves at most 10 requests per minute per requester (section 8) and ignores further ones without an answer; the requester's request timeout then ends them.

   When all checks pass, the source opens its own `control` session to the requester and sends `transferOffer` (7 item 1). Items that the walk skips (7.7 item 4) are left out, and the source's user is not told. Before it serves a request, the source cancels its unfinished `files` transfer to the same requester, if there is one, with reason `superseded`. A repeated request with the `transferIdentifier` of a transfer that the source already serves changes nothing. A `transferCancel` whose `transferIdentifier` names a pending request, not a transfer, ends that request without an answer.
3. Offer: `manifestStreaming` is false, and `totalBytesEstimate` and `totalEntryCountEstimate` are present and exact. The totals are within section 8. An `image` offer has one item of kind `file`.
4. Decision: the receiver answers without asking its user and never shows an incoming request.
   - `image`: `accepted` only when the sender is trusted by pairing (4.3), the receiver's clipboard sync is on, and the offer meets step 3.
   - `files`: `accepted` only when the offer meets step 3 and its `transferIdentifier` names a request with three properties: this receiver sent it to the sender's fingerprint, less than the request timeout of section 8 ago, and its user has not cancelled it. A `files` offer that answers no such request is declined.
   - Both kinds: `insufficientStorage` when the totals do not fit (7.6), and `declined` in every other case. `trustSender` is false. The sender of an `image` treats `declined` and `insufficientStorage` as not delivered and shows no error. For `files`, the requester shows the outcome on its history entry.
5. Destination: the receiver's clipboard cache (D-68), never the save folder. 7.8 and 7.9 apply with the cache folder as the save folder.
6. Enforcement: when the manifest or the received data passes the offered totals or a limit of section 8, the receiver sends `transferCancel` with reason `limitExceeded` and deletes the transfer's data. A receiver whose clipboard sync, or for `files` whose "Sync copied files", is turned off during a clipboard transfer cancels it with reason `clipboardSyncDisabled`.
7. All or nothing: the receiver uses the content only after `transferCompleted` with `failedEntryCount` 0, and an `image` only when the file decodes as PNG or JPEG. It writes an `image` to its clipboard. For `files` it runs the action its user chose (D-71 point 4). Otherwise it deletes the transfer's data.
8. Newest wins: when the sender of an `image` has a newer clipboard item for the same receiver, it sends `transferCancel` with reason `superseded` for every unfinished `image` transfer to that receiver. A newer clipboard item never cancels a `files` transfer; step 2 allows one per requester.
9. Restarts: a clipboard transfer resumes after a network loss (7.3), but not after a restart of either side. A sender that restarts sends `transferCancel` with reason `superseded` when it reaches the receiver again. A receiver that restarts deletes the data of its unfinished clipboard transfers, records them as failed with `transferExpired`, and forgets its pending requests. It answers a later `transferResumeRequest` for such a transfer with `error` code `transferExpired` (7.3 step 8). The requester may send a new request.
10. Identifiers: for an `image`, the `transferIdentifier` is also the clipboard item identifier in both histories, keyed with the peer (step 1). A `files` transfer is linked to its clipboard item by the request, keyed by (source fingerprint, `transferIdentifier`) on the requester and (requester fingerprint, `transferIdentifier`) on the source.
11. Text items. A `clipboardItem` with `text` or `link` has no limit of its own beyond the control JSON limit. A source never sends a text whose encoded message would pass it; its history shows that item as not synced because it is too large. `link` is a hint for display. A receiver treats an item as a link, for display and for its setting that opens links automatically (CLIPBOARD.md), only when its own check finds exactly one `http` or `https` URL and nothing else, whatever `contentKind` says.

Every value of the `transferCancel` reason: `userRequested` (a user cancelled; also a transfer to a device that its user removed from the trusted devices), `superseded` (7.11 steps 2, 8 and 9), `limitExceeded` (7.11 steps 2 and 6), `clipboardItemUnavailable` (7.11 step 2), `clipboardSyncDisabled` (7.11 steps 2 and 6). Ordinary transfers use only `userRequested`.

### 7.12 Pause and continue

1. Either side pauses with `transferPause` and lifts its own pause with `transferContinue`. Each side's pause is independent: data moves only while neither side has a pause in force. The receiver pauses with `userRequested`, `insufficientStorage` or `storageUnavailable` (7.6), the sender only with `userRequested`. A `transferContinue` from a side without a pause in force changes nothing.
2. When a pause starts, the sender starts no new chunk. It finishes the chunks in progress, and the receiver closes the batches of all streams (7.1). When the chunks in progress on a data stream have been sent, the sender closes that `transferData` session gracefully: once the stream has no unacknowledged chunk, or at once when the receiver has a storage pause in force, whose chunks are never acknowledged (step 3). The control session stays open with the idle Ping interval and silence timeout of section 8, so the pause consumes no retention time (D-35 point 1).
3. A receiver paused for storage discards chunk data without writing or acknowledging it (7.6 step 3). Its unacknowledged chunks are sent again after the continue.
4. When the last pause is lifted, the sender starts the stream rule again from two streams (7.10) and sends the unacknowledged chunks first.
5. A pause survives reconnects and restarts: each side keeps its own pause in its journal and sends it again after each `transferResumeRequest` (7.3 step 6).
6. Cancel works during a pause (7.5).

### 7.13 Entry restarts

An entry restart discards all progress of one entry on both sides and sends it again from chunk 0. It happens when the source changed (7.7 step 2, 7.5 step 2) or the entry digests differ (7.2 step 4). At most three restarts per entry (section 8).

1. Restarts happen only at a resume. Chunks and acknowledgements of the old entry can still be in flight on any stream, so a restart is never applied while the transfer's sessions are open.
2. Sender restart. To restart entry E, the sender:
   1. stops starting chunks;
   2. commits to its journal: E's restart count plus one, the new `sizeBytes` and `modifiedAtEpochMilliseconds`, the restart as pending, and E's acknowledged chunks and digests removed;
   3. closes every session of the transfer;
   4. reconnects at once, without backoff;
   5. sends `entryRestart` for every pending restart, then `transferResumeRequest` (7.3 step 6).
   A restart stays pending until a `resumeState` reports that entry with a restart count at least as high, or reports it completed or failed.
3. Receiver. It applies an `entryRestart` only on a newly bound `control` session, before that session's `transferResumeRequest`; at any other time the message is `unexpectedMessage`. When `restartCount` is above its own count for E, it deletes E's `.wdtpart` file and verified chunks, takes the new count, size and modification time, and ends a pending request for E. For an entry that is not in its manifest yet, it records only the count. A count at or below its own changes nothing. Its `resumeState` then shows the restarted entries.
4. Receiver request. The receiver asks for a restart with `entryRestartRequest`, carrying its current count for E. From then until the restart arrives, or E gets an outcome, it discards E's chunk data without writing or acknowledging it. It sends the request again after the last page of each `resumeState` while it is pending.
5. Sender answer to a request. When the request's count equals the sender's own count for E, the sender restarts E as in step 2, or, when E already had three restarts, sends `entryUnavailable` with `sourceChanged`. A request with a lower count is stale and changes nothing.
6. Restart reasons: `sourceChanged` and `entryDigestMismatch` travel in the messages. `partialDataLost` is local (7.3 step 9): it discards progress without a message and without counting as a restart.

### 7.14 Transfer state machine contract (D-25)

Each implementation has one sender state machine and one receiver state machine per transfer: `core/transfer` in Kotlin, `wdt-transfer` in Rust. A state machine performs no I/O and reads no clock. It receives inputs and returns outputs, and the same inputs in the same order give the same outputs in the same order. A driver owns the ports below, turns their results into inputs, and carries out the outputs. The reliability vectors (11 item 12) drive the state machines directly.

Ports, each a small interface with one responsibility, implemented per platform and replaced by fakes in tests:

| Port | Responsibility | Used for |
|---|---|---|
| `Transport` | Opens and closes sessions, sends records, reports session events (CROSS_LANGUAGE_NETWORKING.md) | both roles |
| `StreamWorker` | One per stream that carries chunks: reads and hashes source chunks (sender), or hashes and writes `.wdtpart` data (receiver), off the cipher thread (D-64 point 4) | both roles |
| `SourceFileStore` | Lists entries, opens sources, reports their identity (7.7) | sender |
| `DestinationFileStore` | Creates and pre-allocates `.wdtpart` files, flushes, publishes, deletes, reports free space and storage state (7.6) | receiver |
| `Journal` | Commits a list of logical records atomically and loads them at start | both roles |
| `MonotonicClock` | Timers and windows: backoff, batches, growth, stalls, free-space checks | both roles |
| `UptimeClock` | Retention time (D-35 point 2) | receiver |
| `RandomSource` | The jitter of the reconnect backoff | sender |
| `NetworkMonitor` | Network change notices (7.4 step 4) | both roles |

Inputs. Every input carries `monotonicMilliseconds`; receiver inputs also carry `uptimeMilliseconds`. Session identifiers are local to one side. A control message inside an input or an output is the JSON object of section 6.

| Input | Fields | Role |
|---|---|---|
| `started` | `records`: the transfer's journal records in commit order, empty for a new transfer. For a new transfer also `offer`, the complete `transferOffer` (the sender's, built by the driver with `sentAtEpochMilliseconds`; the receiver's, as received), and for the receiver `sessionIdentifier`, the control session that carried it | both |
| `stopping` | none: the process is about to stop | both |
| `userCommand` | `command` = `pause`, `continue`, `cancel` or `retry` (`retry`: sender only). With `cancel` also `reason`, a `transferCancel` reason: `userRequested` for a user, for the removal of the peer from the trusted devices and for "Reset identity" (4.3); the reasons of 7.11 for clipboard transfers | both |
| `decisionMade` | `decision` = `accepted`, `declined` or `busy`, and `trustSender` (true only with `accepted`): the answer to `requestDecision`, from the user or from the driver's policy (`busy`, 7.11 step 4) | receiver |
| `timerFired` | `timerName` | both |
| `sessionOpened` | `sessionIdentifier`, `streamIndex`. Sender: the session has finished the `deviceHello` exchange. Receiver: the session layer has bound it to this transfer (4.9); for a control session the binding message follows as `controlMessageReceived` | both |
| `sessionClosed` | `sessionIdentifier`, `reason` (a `sessionClosed` reason of 7.15; the reason of `closeSession` when the machine closed it), optional `failureKind` and `errorCode`; sender: also `jitterPermille` | both |
| `connectFailed` | `streamIndex`, `reason` = `refused` (the responder answered with `error`), `connectionRefused`, `unreachable`, `connectionReset`, `networkLost`, `silenceTimeout`, `protocolViolation` or `unexpected`; optional `failureKind` (a failed handshake, 4.2) and `errorCode` (the responder's `error`); `jitterPermille` | sender |
| `controlMessageReceived` | `sessionIdentifier`, `message`: a valid message (1.3) of this transfer | both |
| `malformedMessageReceived` | `sessionIdentifier`: a malformed message that names this transfer (6.2 rule 3) | both |
| `journalCommitted` | `commitIdentifier`, `result` = `committed`, `insufficientStorage`, `storageUnavailable` or `failed` | both |
| `networkChanged` | none | both |
| `peerSeen` | none: discovery sees the receiver | sender |
| `manifestEntriesListed` | `entries`: 0 to 500 manifest entries of section 6 in index order, each with an added `sourceReference` (an opaque string of `SourceFileStore`); `listingComplete` | sender |
| `dataWritten` | `sessionIdentifier`, `byteCount`: DataSegment payload bytes written to the socket since the previous `dataWritten` of that session, reported at least every 250 ms while bytes are written | sender |
| `chunkSent` | `sessionIdentifier`, `entryIndex`, `chunkIndex`, `chunkLength`, `chunkDigest` | sender |
| `chunkReadFailed` | `sessionIdentifier`, `entryIndex`, `chunkIndex`, `reason` = `sourceChanged` (with the new `sizeBytes` and `modifiedAtEpochMilliseconds`), `sourceDeleted` or `sourceUnreadable` | sender |
| `chunkHashed` | `entryIndex`, `chunkIndex`, then `chunkDigest`, or `reason` with its fields as in `chunkReadFailed` | sender |
| `sourceInspected` | `entryIndex`, then `sizeBytes` and `modifiedAtEpochMilliseconds`, or `reason` = `sourceDeleted` or `sourceUnreadable` | sender |
| `entryDigestComputed` | `entryIndex`, `entryDigest` | both |
| `chunkStarted` | `sessionIdentifier`, `entryIndex`, `chunkIndex`: the first record of a chunk arrived | receiver |
| `chunkVerified` | `sessionIdentifier`, `entryIndex`, `chunkIndex`, `chunkLength`, `chunkDigest` | receiver |
| `chunkFailed` | `sessionIdentifier`, `entryIndex`, `chunkIndex`, `reason` = `digestMismatch`, `writeFailed`, `insufficientStorage`, `storageUnavailable` or `differsFromVerified` (a `compare` found another digest) | receiver |
| `entryCreated` | `entryIndex`, `result` = `created`, `pathRejected`, `fileTooLargeForDestination`, `insufficientStorage` or `storageUnavailable`; `savedRelativePath` for a created directory | receiver |
| `filesFlushed` | `flushIdentifier`, `result` = `flushed`, `writeFailed`, `insufficientStorage` or `storageUnavailable` | receiver |
| `entryPublished` | `entryIndex`, then `savedRelativePath`, or `errorCode` | receiver |
| `freeSpaceChecked` | `availableBytes`; during a storage pause also `bytesStillToAllocate` (7.6 step 3), computed by `DestinationFileStore` | receiver |
| `partialEntriesChecked` | `lostEntryIndexes` | receiver |
| `storageStateChanged` | `available` (boolean) | receiver |

Outputs:

| Output | Fields | Role |
|---|---|---|
| `openSession` | `streamIndex` | sender |
| `closeSession` | `sessionIdentifier`, `mode` = `graceful` (after the queued records, CROSS_LANGUAGE_NETWORKING.md "Close, graceful") or `abort`, `reason` = `completed`, `superseded`, `refused` or `protocolViolation` | both |
| `sendControlMessage` | `sessionIdentifier`, `message` | both |
| `startTimer` | `timerName`, `clock` = `monotonic` or `uptime`, `delayMilliseconds` (final: the machine has applied any jitter) | both |
| `cancelTimer` | `timerName` | both |
| `listManifestEntries` | `fromEntryIndex`; the driver answers from the sender's journal for entries already listed, then continues the walk | sender |
| `startChunk` | `sessionIdentifier`, `entryIndex`, `chunkIndex` | sender |
| `hashChunk` | `entryIndex`, `chunkIndex`: read and hash without sending (7.2 step 1) | sender |
| `inspectSource` | `entryIndex`: report the source's current size and modification time | sender |
| `computeEntryDigest` | `entryIndex`: BLAKE3 over the journaled chunk digests (7.2 step 1) | both |
| `requestDecision` | none | receiver |
| `checkFreeSpace` | none | receiver |
| `setChunkDisposition` | `sessionIdentifier`, `entryIndex`, `chunkIndex`, `disposition` = `write`, `discard`, `wait` or `compare` (hash without writing and compare with the journaled digest) | receiver |
| `createEntry` | `entryIndex`: create the directory, or create and pre-allocate the `.wdtpart` file, after 7.8 and 7.9 | receiver |
| `flushFiles` | `flushIdentifier`, `entryIndexes` | receiver |
| `publishEntry` | `entryIndex`: 7.2 step 3 up to, and not including, the journal commit | receiver |
| `deletePartFiles` | `entryIndexes`, or `allWithoutOutcome` true | receiver |
| `checkPartialEntries` | `entryIndexes` | receiver |
| `commitJournal` | `commitIdentifier`, `records` | both |
| `emitTrace` | one event of 7.15 without `monotonicMilliseconds`, `epochMilliseconds` and `implementation`, which the driver adds | both |
| `transferEnded` | `outcome` = `completed`, `cancelled` or `failed`; `errorCode` with `failed`; `reason` with `cancelled` when known | both |

Configuration. The driver constructs each machine with these values, which a vector carries in `configuration`:

| Field | Role | Value |
|---|---|---|
| `transferIdentifier` | both | the transfer |
| `maximumParallelStreams` | both | this device's `deviceHello` value |
| `peerMaximumParallelStreams` | receiver | the sender's `deviceHello` value |
| `senderTrust` | receiver | `pairing`, `incomingOffer` or `unknown`, when the offer arrived |
| `automaticAccept` | receiver | true when the receiver's setting accepts this sender without asking; never with `senderTrust` `unknown` |
| `timedWindowMilliseconds` | sender | 900,000 (7.3 step 4); L2 and L3 vectors may set a test period |
| `retentionMilliseconds` | receiver | 900,000 (7.3 step 5); likewise |

Determinism:

- Identifiers. `commitIdentifier` and `flushIdentifier` are two counters of each machine instance. Each starts at 1 when the machine is constructed and grows by 1 with every `commitJournal` or `flushFiles` output.
- Jitter. For every `sessionClosed` and `connectFailed` input of the sender, the driver draws `jitterPermille`, an integer from 0 to 400, from `RandomSource`. A backoff delay is `floor(base * (800 + jitterPermille) / 1000)` milliseconds, which is the ±20% of 7.3 step 2.
- Clocks. The machine reads no clock. Durations come from input times and timers. The wall clock appears only in the `offer` that the driver builds; the sender sends that object unchanged each time (7.3 step 6). The `Journal` port stamps outcome records with the wall clock for their 7-day deletion (7.5 step 10); the stamp is not a field of a record.
- Message size. Where a message is split at the control JSON limit (cross-field rule 4), its size is that of the compact encoding: no whitespace outside strings; every character as raw UTF-8 except `"`, `\` and U+0000 to U+001F, which are written as `\"`, `\\`, `\b`, `\f`, `\n`, `\r`, `\t` or `\u00XX`. Senders write control messages in an encoding of that length.
- Order. Within one step, outputs follow exactly the order in which the row lists them, the outputs of a procedure in the place where the row names it. A trace stands where its row writes it, also when it describes the input. A "for each" phrase writes the outputs it names for one item, then for the next, and is done before the row goes on; two such phrases are two loops. The one output that no row lists: every `journalCommitted` with `committed` that the state does not ignore (a terminal state ignores every input, `ending` every input but its own commit) first gives `emitTrace` `journalCommitted` with the number of chunks the commit recorded. An action that applies to several sessions, streams, entries or chunks runs in ascending `streamIndex`, then `entryIndex`, then `chunkIndex`; this includes the batches that a pause or a cancel closes.
- Trace. The machine writes every event of 7.15 except `sessionOpened` and `handshakeCompleted`, which the driver writes, because only it sees the connection and the handshake.
- Timers. A timer runs from its `startTimer` until its `timerFired` input or its `cancelTimer`. `startTimer` of a running timer restarts it. The machine writes `cancelTimer` only for a running timer: a row or procedure that cancels a timer that does not run writes nothing for it. Timers cancelled in one place are cancelled in the order of the timer name list, timers of one name in ascending index. The driver drops a `timerFired` that a `cancelTimer` or a restart has overtaken. A terminal state cancels every timer without `cancelTimer` outputs.
- Commits. The sender never waits for its own commits: a lost sender commit costs repeated work, never data, because the offer, chunks and restarts are sent again and `resumeState` is authoritative. The receiver waits for `journalCommitted` where the transitions say "after the commit". A commit whose result is not `committed` leaves the journal as before and is handled as the transitions say.
- Notation. In the transition tables, an input named by a message type is `controlMessageReceived` with that message; "stream n" is the session of stream n; "the entry" is the entry that the input names. A `sendControlMessage` on the control session is left out when no control session is open; the rest of the row still applies, and the message is covered later (the decision by a repeated offer, pauses and restart requests by the resume, outcomes by `resumeState`). A condition at the start of a procedure or row ("when ...") governs all of its outputs: when it does not hold, they are not written.
- Default. A pair of state and input matches at most one row, after the conditions that the rows name; a pair that no row matches gives no output and keeps the state. A control message that the role may receive (section 6) but that the current state does not list is ignored, because it may have been in flight when the state changed. Exceptions, answered with one `sendControlMessage` of a session `error` (code `unexpectedMessage`, no `detail`) on the message's session, with no other output and the state kept: in sender `offering`, `chunkAcknowledgementBatch`, `chunkRejection`, `entryCompletionBatch`, `entryRestartRequest`, `transferPause`, `transferContinue` and `resumeState`; in receiver `deciding`, `manifestBatch`, `entryEndBatch`, `entryUnavailable`, `transferPause`, `transferContinue` and `transferResumeRequest`; and the messages that the rows mark so. The listed messages need an accepted transfer, and no side sends one on a session before the decision has passed on that session, so none can be in flight.

Timer names: `reconnect`, `timedWindow`, `sessionStable` (the 60 seconds that reset the backoff), `streamReconnect` with the stream index appended, `acknowledgementBatch` with the stream index appended (`acknowledgementBatch1`), `entryBatch` (the 250 ms of `entryEndBatch` and `entryCompletionBatch`), `growthWindow`, `streamProgress` with the stream index appended (streams 1 to 3 only, the stall time of 7.4 step 5), `sourceReadRetry` with the entry index appended, `freeSpaceCheck`, `retention` (uptime clock) and `retentionPersist` (uptime clock, the 60 seconds of 7.3 step 5).

Journal records. Both roles key them by (peer fingerprint, `transferIdentifier`) (1.1); each implementation maps them to its own tables. A vector compares records exactly, with these fields:

| Record | Role | Fields |
|---|---|---|
| `offerSent` | sender | `offer` |
| `decisionReceived` | sender | `decision`: the `transferDecision` message |
| `manifestEntriesListed` | sender | `entries` as in the input, `listingComplete` |
| `chunksAcknowledged` | sender | `chunks`: objects with `entryIndex`, `chunkIndex`, `chunkDigest` |
| `entryRestarted` | sender | `entryIndex`, `restartCount`, `sizeBytes`, `modifiedAtEpochMilliseconds`, `reason`; pending until `entryRestartConfirmed` |
| `entryRestartConfirmed` | sender | `entryIndex`, `restartCount` |
| `entryUnavailableSent` | sender | `entryIndex`, `reason` |
| `entryOutcomeReceived` | sender | `entryIndex`, `outcome` (`verified` or `failed`), `errorCode` with `failed` |
| `cancelRequested` | sender | `reason` |
| `offerReceived` | receiver | `offer` |
| `decisionSent` | receiver | `decision`: the `transferDecision` message |
| `manifestEntriesReceived` | receiver | `entries`: the new entries of one `manifestBatch`; `manifestComplete` |
| `chunksVerified` | receiver | `chunks`: objects with `entryIndex`, `chunkIndex`, `chunkDigest` |
| `entryProgressLost` | receiver | `entryIndex` (7.3 step 9) |
| `entryRestartApplied` | receiver | `entryIndex`, `restartCount`, `sizeBytes`, `modifiedAtEpochMilliseconds`, `reason` |
| `entryRestartRequested` | receiver | `entryIndex`, `restartCount`, `reason`; pending until a restart with a higher count is applied or the entry has an outcome |
| `entryEndRecorded` | receiver | `entryIndex`, `sizeBytes`, `chunkCount`, `entryDigest` |
| `entryOutcomeRecorded` | receiver | `entryIndex`, `outcome`, `errorCode` with `failed`, `savedRelativePath` with `verified` |
| `retentionConsumed` | receiver | `retentionMilliseconds`: the total consumed so far, never a clock reading |
| `pauseChanged` | both | `pausedBy` (`sender` or `receiver`), `reasons`: that side's reasons in force after the change, empty when lifted |
| `transferEnded` | both | `outcome`, `errorCode` with `failed`, `reason` with `cancelled` when known; receiver: also `decision` when one was made. On the receiver it is the outcome record of 7.5 step 10 |

The receiver's name mapping per directory (7.9) is state of `DestinationFileStore`, kept in its own table of the same database, not a record of the machine. Counts of digest and write failures per chunk are not journaled (7 item 6).

Rules of the contract:

1. Durability order (D-25, 7.1). A batch closes with `flushFiles`; only after `filesFlushed` with `flushed` comes `commitJournal`; only after `journalCommitted` with `committed` comes the `sendControlMessage` with the acknowledgement. Publishing follows 7.2 step 3 in the same way.
2. The batch values (receiver) and the window and growth values (sender) are those of 7.1, 7 item 5 and 7.10: one open batch per stream, closed at 16 MiB of chunk data or more, 32 chunks, 250 ms, a stream end or failure, a pause or a cancel; at most 32 MiB and 64 chunks unacknowledged per stream on the sender; 4-second windows and a 15 percent gain for growth, from two streams up to the agreed maximum. The rate of a growth window is the sum of the `byteCount` of the `dataWritten` inputs inside it.
3. Inputs from a session that the state machine has closed, or that 7.3 step 7 superseded, are ignored. `sessionClosed` for a stream arrives after every chunk input of that stream.
4. Output order: "Order" above.
5. Memory does not depend on file size or entry count (TRANSFER_RELIABILITY.md section 8): manifest entries, chunk digests and verified ranges live in the journal; the state machine holds the entries in progress, range sets, the digests of unacknowledged chunks (at most 64 per stream) and at most two manifest batches.

#### Sender states and transitions

| State | Meaning |
|---|---|
| `connecting` | No control session. A connect attempt or the `reconnect` timer runs, within the timed window. The first state of every sender |
| `offering` | Control session open, offer sent, no decision yet |
| `resuming` | Accepted; control session open; `transferResumeRequest` sent; waiting for the last `resumeState` page |
| `sending` | Accepted; control session open; resumed or new; no pause in force |
| `paused` | As `sending`, with a pause of either side in force |
| `cancelling` | `transferCancel` sent on the open control session; waiting for the answer (7.5 step 6) |
| `waitingForDevice` | The timed window ended without a control session (7.3 step 4) |
| `completed`, `cancelled`, `failed` | Terminal: every input is ignored. The driver answers later messages about the transfer |

Besides its state, the sender keeps: the decision and the agreed maximum; the pause reasons of each side; a pending cancel reason; pending restarts; the backoff `attempt` (from 0) and `base` (from 1,000 ms), and one more backoff per data stream; per stream whether an `openSession` waits for its `sessionOpened` or `connectFailed`, the time of its last acknowledgement, its stalls in a row and whether stalls put it out of use; the times of the receiver's last 60 `transferPause` and `transferContinue` messages; the growth state of `growthStep`; per stream the chunk in progress and the unacknowledged chunks with their digests; the re-send queue; up to two listed manifest batches; the pending entry ends; the read retries per entry; the acknowledged chunk ranges restored from its records.

Procedures:

- `schedule`: (1) the ready chunks are first the re-send queue, then the chunks of listed entries that were never started, each in ascending order; a zero-byte file has one chunk of length 0, a directory none. (2) Only in `sending`: for each open stream that carries chunks (stream 0 and the open `transferData` sessions that growth has not retired) and has no chunk in progress, `startChunk` with the first ready chunk that fits its window (7 item 5). (3) Then, while the listing is not complete, no listing is outstanding and fewer than two listed batches still hold chunks that were never started: `listManifestEntries` from the next index.
- `scheduleReconnect`: `attempt` + 1; delay = `floor(base * (800 + jitterPermille) / 1000)` with the input's `jitterPermille`; `base` = min(2 × `base`, 30,000). Outputs `startTimer` `reconnect` (`monotonic`, delay), then `emitTrace` `reconnectScheduled` (`attempt`, `delayMilliseconds` = delay).
- `loseSessions(immediately)`: `closeSession` (`abort`, `superseded`) for each open session; chunks in progress and unacknowledged chunks go to the re-send queue; `cancelTimer` for each of `sessionStable`, every `streamReconnect`, `entryBatch`, `growthWindow` and every `streamProgress` that runs, in this order (the timer name list); `startTimer` `timedWindow` (`monotonic`, `timedWindowMilliseconds`) unless it runs; then `openSession` 0 when `immediately`, otherwise `scheduleReconnect`. Next state `connecting`.
- `startStreams`: the growth rule starts again (7.10 step 5) from the streams that are open. When the agreed maximum is at least 2 and stream 1 is neither open, nor waiting for an `openSession`, nor out of use: `cancelTimer` `streamReconnect1`, `openSession` 1. When the agreed maximum is at least 3 and growth was not ended by a refused session since the control session opened, growth goes on: no stream is on trial, R is unknown, a settle window is due, and `startTimer` `growthWindow` (4,000) starts the first window with B = 0. Then `schedule`.
- `growthStep` (7.10 in terms of the machine). Growth state: whether growth goes on; the current window's B, the sum of the `byteCount` of the `dataWritten` inputs since the window started, and whether the window still counts; whether a settle window is due; R, the B of the last measured count, when known; the stream on trial, when there is one; the sessions that growth retired; whether growth was ended by a refused session since the control session opened (a refused `transferData` session, or a stream put out of use by stalls; cleared when a control session opens). A window still counts when, at the end of every step since the one that started it, that one included, the state was `sending`, no `openSession` for a stream 1 to 3 waited, no `streamReconnect` timer ran, and at least one ready chunk (`schedule` (1)) was not started; this is 7.10 step 1. Every window lasts the 4,000 ms of the timer, so B stands for the rate. At the end of a window: a window that no longer counts gives no measurement. A counted window while a settle window is due ends the settling. Any later counted window measures the count. With a stream on trial, it stays, no longer on trial, when 100 × B ≥ 115 × R in exact integer arithmetic, and R becomes B; otherwise the stream on trial is retired and growth ends. Without a stream on trial, R becomes B. When R has just become B and a stream index below the agreed maximum is neither open nor out of use: `openSession` with the lowest such index, which goes on trial, and a settle window is due again; otherwise growth ends. Then, after every window, counted or not, while growth goes on: `startTimer` `growthWindow` (4,000), and the next window starts with B = 0. A retired session gets no new chunks (`schedule` (2)); in `sending` it gets `closeSession` (`graceful`, `completed`), then `cancelTimer` `streamProgress` n, as the last outputs of the first step, the growth step included, after which it has no chunk in progress and no unacknowledged chunk; in `paused`, `closeIdleStreams` closes it. A retired session is never reopened.
- `closeIdleStreams` (in `paused`, after every input that can leave a stream idle): each `transferData` session without a chunk in progress, and with no unacknowledged chunk or with a storage pause of the receiver in force, gets `closeSession` (`graceful`, `completed`), then `cancelTimer` `streamProgress` n for its stream n; its unacknowledged chunks go to the re-send queue. Every close of a data session by the machine cancels that stream's `streamProgress` timer in the same way, because rule 3 drops the `sessionClosed` that would otherwise cancel it.
- `restartEntry(entry, reason, sizeBytes, modifiedAtEpochMilliseconds)`: with 3 restarts of the entry already, `entryUnavailable(entry, sourceChanged)`; otherwise, when the new `sizeBytes` in place of the entry's would make the size sum of the listed entries pass 2^53 - 1 (7 item 3), `endTransfer(failed, limitExceeded, transfer error limitExceeded)`; otherwise `commitJournal` [`entryRestarted`], `emitTrace` `entryRestarted`, `loseSessions(immediately)` (7.13 step 2).
- `entryUnavailable(entry, reason)`: `sendControlMessage` `entryUnavailable`, `commitJournal` [`entryUnavailableSent`], `emitTrace` `entryUnavailable`; the entry's chunks leave every queue and window; `schedule`.
- `sendEntryEnds`: `sendControlMessage` `entryEndBatch` with up to 64 pending entry ends, then `emitTrace` `entryEnded` for each; `startTimer` `entryBatch` (250) when more remain pending, otherwise `cancelTimer` `entryBatch`.
- `endTransfer(outcome, code or reason, message)`: `sendControlMessage` the message, when one is given and a control session is open; `commitJournal` [`transferEnded`]; `closeSession` (`graceful`, `completed`) for each open session; `emitTrace` of the terminal event (`transferCompleted` with the counts of the receiver's `transferCompleted`); `transferEnded`. Next state: the outcome.

| State | Input | Outputs in order, then the next state |
|---|---|---|
| none | `started` without records | `commitJournal` [`offerSent`], `startTimer` `timedWindow`, `openSession` 0 → `connecting` |
| none | `started` with records | Memory comes from the records. A clipboard transfer (`clipboardContentKind` other than `none`) without `cancelRequested` first gets `commitJournal` [`cancelRequested` `superseded`] (7.11 step 9). Then `startTimer` `timedWindow`, `openSession` 0 → `connecting` |
| `connecting`, `waitingForDevice` | `sessionOpened` 0 | `cancelTimer` `reconnect` and `timedWindow`; `startTimer` `sessionStable` (60,000); `emitTrace` `reconnectSucceeded` unless this is the machine's first control session. Then: with a pending cancel, `sendControlMessage` `transferCancel` → `cancelling`; without a decision, `sendControlMessage` the offer, `emitTrace` `offerSent` → `offering`; after `accepted`, the receiver's pause reasons are cleared, because the receiver sends them again before its first page (7.3 step 6), the pending entry ends are dropped, and the sender sends `sendControlMessage` `entryRestart` for each pending restart, then `transferResumeRequest`, then `transferPause` with `userRequested` when its own pause is in force → `resuming` |
| `connecting` | `connectFailed` for stream 0 | `emitTrace` `sessionClosed` (`streamIndex` 0 with the input's fields), `scheduleReconnect` |
| `connecting` | `timerFired` `reconnect` | `openSession` 0 |
| `connecting` | `timerFired` `timedWindow` | With a pending cancel: `endTransfer(cancelled, its reason)` (7.5 step 6). Otherwise `cancelTimer` `reconnect` → `waitingForDevice` |
| `connecting` | `networkChanged`, `userCommand` `retry` | `emitTrace` `networkChanged` (for that input only); when no connect attempt runs, `cancelTimer` `reconnect`, `openSession` 0 |
| `connecting` | `userCommand` `cancel` | `commitJournal` [`cancelRequested`]; the cancel is sent when a control session opens |
| `waitingForDevice` | `peerSeen`, `networkChanged`, `userCommand` `retry` | `emitTrace` `networkChanged` (for that input only); `attempt` = 0 and `base` = 1,000; `startTimer` `timedWindow`; `openSession` 0 when no attempt runs → `connecting` |
| `waitingForDevice` | `connectFailed` for stream 0 | `emitTrace` `sessionClosed` |
| `waitingForDevice` | `userCommand` `cancel` | `endTransfer(cancelled, its reason)` without a message: the receiver expires the transfer (7.5 step 9) |
| `connecting`, `offering`, before a decision | `userCommand` `pause`, `userCommand` `continue` | No output: a pause exists only after `accepted`, and the UI offers it only then |
| `connecting`, `resuming`, `sending`, `paused`, `cancelling`, `waitingForDevice`, after `accepted` | `userCommand` `pause` | When the own pause is not in force: `sendControlMessage` `transferPause` `userRequested` when a control session is open; `commitJournal` [`pauseChanged`]; `emitTrace` `transferPaused` (`sender`, `userRequested`). From `sending`: `cancelTimer` `growthWindow`, `closeIdleStreams` → `paused` |
| the same | `userCommand` `continue` | When the own pause is in force: `sendControlMessage` `transferContinue` when a control session is open; `commitJournal` [`pauseChanged`]; `emitTrace` `transferContinued` (`sender`). In `paused` with no pause left: `startStreams` → `sending` |
| `offering` | `transferDecision` `accepted` | Agreed maximum = min(`maximumParallelStreams`, the decision's value); `commitJournal` [`decisionReceived`], `emitTrace` `decisionReceived`, `startStreams` → `sending` |
| `offering` | `transferDecision` other than `accepted` | `emitTrace` `decisionReceived`, `endTransfer(failed, transferDeclined, busy or insufficientStorage)` without a message |
| `offering`, `resuming`, `sending`, `paused`, `cancelling` | `error` with this `transferIdentifier` | `endTransfer` without a message (6.2 rule 2): cancelled for code `cancelled`, and in `cancelling` also for `transferNotFound`; otherwise failed with the code |
| `offering`, `resuming`, `sending`, `paused` | `transferCancel` from the receiver | `endTransfer(cancelled, its reason)` without a message |
| `offering`, `resuming`, `sending`, `paused`, `cancelling` | `malformedMessageReceived` | `endTransfer(failed, malformedMessage, transfer error malformedMessage)` |
| `offering`, `resuming`, `sending`, `paused`, `cancelling` | `sessionClosed` of the control session | `emitTrace` `sessionClosed`, `loseSessions` with backoff → `connecting` |
| `offering`, `resuming`, `sending`, `paused` | `userCommand` `cancel` | `commitJournal` [`cancelRequested`], `sendControlMessage` `transferCancel`, for each `transferData` session `closeSession` (`abort`, `superseded`) and `cancelTimer` `streamProgress` n, its chunks forgotten → `cancelling` |
| `connecting`, `offering`, `resuming`, `cancelling`, `waitingForDevice` | `sessionOpened` for stream 1 to 3 | `closeSession` (`abort`, `superseded`) |
| any with a control session | `timerFired` `sessionStable` | `attempt` = 0, `base` = 1,000; no output |
| `resuming`, `sending`, `paused` | `transferPause` or `transferContinue` from the receiver past the pause message rate (section 8) | `endTransfer(failed, limitExceeded, transfer error limitExceeded)`. Every such message in these states counts; the other rows for the two messages apply only within the rate |
| `resuming` | `transferPause` from the receiver | `commitJournal` [`pauseChanged`], `emitTrace` `transferPaused` (`receiver`, its reason) |
| `resuming` | `transferContinue` from the receiver | When a receiver pause is in force: `commitJournal` [`pauseChanged`], `emitTrace` `transferContinued` (`receiver`); the state stays `resuming`. A receiver in `resuming` can pause and continue before its last page; without this row the sender would wait in `paused` for a continue already sent |
| `resuming` | `resumeState`, not the last page | Kept; no output |
| `resuming` | `resumeState`, last page | `emitTrace` `transferResumed`; the re-send queue is emptied; `commitJournal` [`entryRestartConfirmed`, one per pending restart that the report confirms (7.13 step 2)] when there is one. The acknowledged set becomes exactly the chunks that the report lists as verified, with the entries it reports completed or failed as done: a chunk that the sender had acknowledged but the report leaves out (7.3 step 9, 7.6 step 4) is no longer acknowledged and counts as never started, like every other chunk of a listed entry without an outcome that the report does not list. `hashChunk` for each reported chunk whose digest the sender has not journaled; `computeEntryDigest` for each entry without an outcome whose chunks are all acknowledged and that waits for no `hashChunk`; `listManifestEntries` from the lowest entry index without an outcome. Then, unless a pause is in force, `startStreams` → `sending`; otherwise → `paused` |
| `sending`, `paused` | `manifestEntriesListed` | Ignored without an outstanding request, or when its first entry is not the requested index (a result of a request from before a reconnect). When the file sizes of the transfer would pass 2^53 - 1 (7 item 3): `endTransfer(failed, limitExceeded, transfer error limitExceeded)`. Otherwise `commitJournal` [`manifestEntriesListed`]; for each `manifestBatch` that the entries at or above the receiver's `manifestEntryCount` make (split at the control JSON limit; `manifestComplete` true on the last one when `listingComplete`), `sendControlMessage` it and `emitTrace` `manifestBatchSent`; `schedule` |
| `sending`, `paused` | `sessionOpened` for stream n of 1 to 3 | `startTimer` `streamProgress` n (30,000); the growth window is discarded (7.10 step 1); `schedule` |
| `sending`, `paused` | `connectFailed` for stream n of 1 to 3 | `emitTrace` `sessionClosed`. With `refused`: the stream stays closed, and growth ends until the next reconnect (7.10 step 5): `cancelTimer` `growthWindow`. Otherwise `startTimer` `streamReconnect` n with the stream's backoff |
| `sending`, `paused` | `sessionClosed` of stream n of 1 to 3 | `emitTrace` `sessionClosed`; `cancelTimer` `streamProgress` n; the stream's chunks go to the re-send queue; the growth window is discarded; `startTimer` `streamReconnect` n with the stream's backoff, unless growth retired the session; `schedule` |
| `sending` | `timerFired` `streamReconnect` n | `openSession` n |
| `paused` | `timerFired` `streamReconnect` n | No output: no stream opens during a pause; `startStreams` reopens streams when the last pause lifts |
| `sending`, `paused` | `dataWritten` | Counted for the growth window; no output |
| `sending`, `paused` | `chunkSent` | `emitTrace` `chunkSent`; the chunk is unacknowledged with its digest; `schedule`; in `paused`, `closeIdleStreams` |
| `sending`, `paused`, `cancelling` | `chunkAcknowledgementBatch` on stream n | `emitTrace` `chunkAcknowledged` for each chunk named for the first time, then `commitJournal` [`chunksAcknowledged`] with them; for n of 1 to 3, the stream's stalls in a row go back to 0 and `startTimer` `streamProgress` n (30,000); `computeEntryDigest` for each entry without an outcome whose chunks are now all acknowledged; `schedule`; in `paused`, `closeIdleStreams`; in `sending`, the close of a retired session that is now idle (`growthStep`). Stream 0 has no progress timer: 7.4 step 5 is about data streams, the session timeouts of section 8 find a control session that stops, and closing it for slowness would cost a reconnect |
| `sending`, `paused` | `chunkRejection` | `emitTrace` `chunkRejected`; the chunk leaves the window for the re-send queue; `schedule` |
| `sending`, `paused` | `chunkReadFailed` | The stream is free. `sourceChanged`: `restartEntry`. `sourceDeleted`: `entryUnavailable`. `sourceUnreadable`: the entry's read retries + 1; for retries 1 to 3, `startTimer` `sourceReadRetry` with the entry index (1,000, 3,000 and 6,000 ms) and the chunk is held; after the third, `entryUnavailable(entry, sourceUnreadable)`. Then `schedule` |
| `sending`, `paused` | `timerFired` `sourceReadRetry` | The held chunk joins the re-send queue; `schedule` |
| `sending`, `paused` | `chunkHashed` | With a digest: `commitJournal` [`chunksAcknowledged`] with it; `computeEntryDigest` when the entry now has every digest. With a reason: as `chunkReadFailed` |
| `sending`, `paused` | `entryDigestComputed` | Skipped when the entry has an outcome by then (the receiver failed it). Otherwise the entry joins the pending entry ends; with 64 pending, `sendEntryEnds`; otherwise `startTimer` `entryBatch` (250) unless it runs |
| `sending`, `paused` | `timerFired` `entryBatch` | `sendEntryEnds` |
| `sending`, `paused`, `cancelling` | `entryCompletionBatch` | For the entries without a known outcome: `commitJournal` [`entryOutcomeReceived`, one per entry], then `emitTrace` `entryCompleted` or `entryFailed` for each; their chunks leave every queue and window; `schedule` |
| `sending`, `paused` | `entryRestartRequest` | With the entry's own count: `inspectSource` (with 3 restarts already: `entryUnavailable(entry, sourceChanged)` instead). With a lower count: stale, nothing (7.13 step 5) |
| `sending`, `paused` | `sourceInspected` | With sizes: `restartEntry` with the request's reason. With a reason: `entryUnavailable` with it |
| `sending` | `transferPause` from the receiver | `commitJournal` [`pauseChanged`], `emitTrace` `transferPaused` (`receiver`, its reason), `cancelTimer` `growthWindow`, `closeIdleStreams` → `paused` |
| `paused` | `transferPause` from the receiver | `commitJournal` [`pauseChanged`], `emitTrace` `transferPaused` (`receiver`, its reason), `closeIdleStreams` |
| `paused` | `transferContinue` from the receiver | When a receiver pause is in force: `commitJournal` [`pauseChanged`], `emitTrace` `transferContinued` (`receiver`); with no pause left, `startStreams` → `sending` |
| `offering`, `resuming`, `sending`, `paused`, `cancelling` | `transferCompleted` | `endTransfer(completed)` without a message: also the answer to a repeated offer or a resume of a transfer that the receiver completed (7.3 step 8) |
| `cancelling` | `transferCancel` | `endTransfer(cancelled, its reason)` without a message |
| `sending` | `timerFired` `growthWindow` | `growthStep` |
| `sending`, `paused` | `timerFired` `streamProgress` n | When another stream had an acknowledgement at most 30,000 ms before this input: the stream's stalls in a row + 1; `closeSession` n (`abort`, `superseded`), with no `cancelTimer`, because the timer has just fired and no longer runs; the stream's chunks go to the re-send queue. At 3 stalls in a row the stream is out of use for the rest of this machine instance, and growth ends as after a refused session: `cancelTimer` `growthWindow`. Otherwise, in `sending`, unless growth retired the session, `openSession` n (7.4 step 5: closed and reopened; its later `sessionClosed` is ignored by rule 3). Then `schedule`. Otherwise `startTimer` `streamProgress` n (30,000) |
| any but terminal | `journalCommitted` `committed` | `emitTrace` `journalCommitted` (Order) and nothing else: the sender never waits for its commits |
| any but terminal | `journalCommitted` other than `committed` | `endTransfer(failed, internalError, transfer error internalError)` |
| `offering`, `resuming`, `sending`, `paused`, `cancelling` | `networkChanged` | `emitTrace` `networkChanged` |

#### Receiver states and transitions

| State | Meaning |
|---|---|
| `deciding` | The offer is journaled; the free space, the policy or the user decides |
| `waitingForSender` | Accepted; no resumed control session. Retention time runs while no control session is open |
| `resuming` | A `transferResumeRequest` arrived; partial entries are being checked (7.3 step 9) |
| `receiving` | Accepted, resumed or new, no pause in force |
| `paused` | As `receiving`, with a pause of either side in force |
| `ending` | The outcome record is being committed; every input is ignored except that commit, the `freeSpaceCheck` timer that retries it, and a user cancel while it retries. The outcome message and the terminal event wait for the commit. While it retries, the user sees the transfer as finishing, with the cause "storage full or unavailable" and the choice to stop waiting |
| `completed`, `cancelled`, `failed` | Terminal: every input is ignored. The driver answers later messages from the outcome records (7.3 step 8) |

Besides its state, the receiver keeps: the decision and the agreed maximum (min(`peerMaximumParallelStreams`, the decision's value)); the control session and the data sessions; the pause reasons of each side; per stream the open batch and the batch being flushed or committed; the entries in progress with their verified chunk ranges, waiting chunks and recorded entry ends; the ranges of entries with an outcome; the next expected manifest index and whether the manifest is complete; the pending completion batch; pending restart requests and which entries already had an entry digest mismatch; the consumed retention time; the failed retries of the `transferEnded` commit in `ending`; the times of the sender's last 60 `transferPause` and `transferContinue` messages; and per chunk its digest and write failure counts (7 item 6).

Procedures:

- `decide(decision, trustSender)`: the `transferDecision` has `maximumParallelStreams` = `maximumParallelStreams` when `senderTrust` is not `unknown` or `trustSender` is true, otherwise 1; with `insufficientStorage` it has `requiredBytes` (`totalBytesEstimate` + 128 MiB) and `availableBytes`. `commitJournal` [`decisionSent`], plus [`transferEnded` failed with the decision's code] in the same commit unless the decision is `accepted`. After the commit: `sendControlMessage` the decision when a control session is open, `emitTrace` `decisionSent`; then unless `accepted`, `emitTrace` `transferFailed`, `transferEnded` → `failed`; with `accepted`, → `receiving` when a control session is open, otherwise `startRetention` → `waitingForSender`. The driver stores the sender as trusted from an incoming offer when it sends a decision with `trustSender` true (7 item 2).
- `startRetention`: `startTimer` `retention` (`uptime`, `retentionMilliseconds` minus the consumed time), `startTimer` `retentionPersist` (`uptime`, 60,000); retention time counts from the input's `uptimeMilliseconds`.
- `stopRetention`: adds the time since `startRetention` to the consumed time; `cancelTimer` `retention` and `retentionPersist`; `commitJournal` [`retentionConsumed`].
- `closeBatch(n)`: nothing for an empty batch. Otherwise `cancelTimer` `acknowledgementBatch` n and the batch takes no more chunks. With written chunks: `flushFiles` for their entries; after `flushed`, `commitJournal` [`chunksVerified`]; after the commit, the write failure counts of those chunks are cleared, then the acknowledgement. Each chunk that waits for this batch (`chunkStarted`) gets `setChunkDisposition` with the batch's result, after the outputs of that result: `compare` after the commit, `write` after a flush result `writeFailed` or a commit result `failed`, and `discard`, unacknowledged, after a storage result. Without written chunks (only re-acknowledged chunks and chunks of entries with an outcome): the acknowledgement at once. The acknowledgement: when stream n's session is open, `sendControlMessage` `chunkAcknowledgementBatch` with every chunk of the batch and `emitTrace` `chunkAcknowledged` for each; then `computeEntryDigest` for each entry whose chunks are all verified and whose end is recorded. A flush result `writeFailed` or a commit result `failed` counts one write failure for each written chunk of the batch (7.1 item 4). When that brings any of them to 3: `addPause(storageUnavailable)` (7.6 step 5), and no chunk of the batch is rejected; they stay unacknowledged, as with a storage result. Otherwise, for each written chunk, `sendControlMessage` `chunkRejection` `writeFailed` on stream n's session when it is open, and `emitTrace` `chunkRejected`. `insufficientStorage` or `storageUnavailable`: `addPause` with it; the chunks stay unacknowledged.
- `addPause(reason)`: when the reason is not in force already: `commitJournal` [`pauseChanged`]; `sendControlMessage` `transferPause` with it when a control session is open; `emitTrace` `transferPaused` (`receiver`, reason); when no pause of either side was in force before, `closeBatch` for each stream; with `insufficientStorage`, `startTimer` `freeSpaceCheck` (10,000). From `receiving` the next state is `paused`; other states keep theirs.
- `removePause(reason)`: when it is in force: `commitJournal` [`pauseChanged`]; the write failure counts are cleared; when no own reason remains, `sendControlMessage` `transferContinue` and `emitTrace` `transferContinued` (`receiver`); then `createEntry`, `publishEntry` or `commitJournal` again for the entries and commits that the pause stopped; in `paused` with no pause of either side left → `receiving`; other states keep theirs.
- `failEntry(entry, code)`: `deletePartFiles` with the entry for a file; `commitJournal` [`entryOutcomeRecorded` failed]; `emitTrace` `entryFailed`; after the commit, `addCompletion`.
- `addCompletion`: the entry joins the pending completion batch; with 64 pending, `sendControlMessage` `entryCompletionBatch` and `finishIfComplete`; otherwise `startTimer` `entryBatch` (250) unless it runs.
- `finishIfComplete`: when the manifest is complete, every entry has a committed outcome and no completion is pending: `endTransfer(completed, transferCompleted)`.
- `endTransfer(outcome, code or reason, message)`: unless completed, `deletePartFiles` with `allWithoutOutcome`; `commitJournal` [`transferEnded`] → `ending`. After the commit: `sendControlMessage` the message when one is given and a control session is open (`transferCompleted` with `verifiedEntryCount`, `failedEntryCount` and `receivedBytes`; the `transferCancel` answer; a transfer `error`); `emitTrace` of the terminal event; `transferEnded` → the outcome.
- `loseControl`: `closeSession` (`abort`, `superseded`) for each data session; `closeBatch` for each stream, whose acknowledgements are then never sent (7.1 item 3); `startRetention` → `waitingForSender`.
- `checkPartialEntries` is never issued while one is outstanding; its result serves every purpose that waits for it (a resume and a storage return check the same entries). It is issued with an empty `entryIndexes` too, so every path takes the same steps; the driver then answers `partialEntriesChecked` with an empty `lostEntryIndexes` without touching storage. The check covers committed chunks only (7.3 step 9): after a restart the machine has no memory of a chunk that passed `chunkVerified` without a committed verification, so that chunk is not verified, not reported lost, not in `resumeState`, and gets `write` when it arrives again.
- `forgetLostEntries(entries)`: when there are any, `deletePartFiles` with them, `commitJournal` [`entryProgressLost`, one per entry], and `emitTrace` `entryRestarted` (`partialDataLost`, the entry's count) for each.

| State | Input | Outputs in order, then the next state |
|---|---|---|
| none | `started` without records | `commitJournal` [`offerReceived`], `emitTrace` `offerReceived`. With `totalBytesEstimate`: `checkFreeSpace`. Otherwise, when `automaticAccept` is true and `clipboardContentKind` is `none`: `decide(accepted, false)`; else `requestDecision`. → `deciding` |
| none | `started` with records | Memory comes from the records. Manifest complete and every entry with a committed outcome: `endTransfer(completed, transferCompleted)`. The process stopped after the last outcome and before `transferEnded` was committed. It has announced nothing, because the outcome message and the terminal event follow that commit, so the sender has no outcome yet and resumes or repeats its cancel; it then gets `transferCompleted` from the driver, which answers from the outcome records once the machine is terminal (7.3 step 8), and that ends a cancelling sender as completed too (7.5 step 6). Without this row, a transfer whose every entry has an outcome would expire when the sender stays away. A clipboard transfer: `endTransfer(failed, transferExpired)` (7.11 step 9). No decision yet: as `started` without records, without the commit and the trace. Retention time used up: `endTransfer(failed, transferExpired)` (7.3 step 5). Otherwise `startRetention` → `waitingForSender` |
| `deciding` | `freeSpaceChecked` | Below `totalBytesEstimate` + 128 MiB: `decide(insufficientStorage)`. Otherwise `decide(accepted, false)` when `automaticAccept` is true and `clipboardContentKind` is `none`, else `requestDecision` |
| `deciding` | `decisionMade` after `requestDecision` | `decide` with its values |
| `deciding` | `userCommand` `cancel` | `decide(declined, false)` |
| `deciding` | `sessionOpened` 0 | It becomes the control session; an older one gets `closeSession` (`abort`, `superseded`) |
| `deciding` | `transferOffer` again | No output. No decision is committed in `deciding`: `decide` leaves `deciding` in the continuation of its commit, and that continuation sends the decision on the control session open then (7.5 step 1) |
| `deciding`, `waitingForSender`, `resuming`, `receiving`, `paused` | `transferCancel` from the sender | `endTransfer(cancelled, its reason, transferCancel with the same reason)` (7.5 step 5) |
| `deciding`, `waitingForSender`, `resuming`, `receiving`, `paused` | `malformedMessageReceived` | `endTransfer(failed, malformedMessage, transfer error malformedMessage)` |
| `deciding`, `waitingForSender`, `resuming`, `receiving`, `paused` | `error` with this `transferIdentifier` | `endTransfer` without a message (6.2 rule 2): cancelled for code `cancelled`, otherwise failed with the code |
| `deciding`, `waitingForSender`, `resuming`, `receiving`, `paused` | `sessionClosed` of the control session | `emitTrace` `sessionClosed`; in `resuming`, `receiving` and `paused` also `loseControl`; in `waitingForSender`, `startRetention` |
| `waitingForSender` | `sessionOpened` 0 | `stopRetention` when it runs; an older control session gets `closeSession` (`abort`, `superseded`) |
| `resuming`, `receiving`, `paused` | `sessionOpened` 0 | Newest wins (7.3 step 7): `closeSession` (`abort`, `superseded`) for each older session of the transfer, `closeBatch` for each stream → `waitingForSender`, without retention: a session is open |
| `waitingForSender` | `transferOffer` again | The sender's pause reasons are cleared: a sender that repeats its offer has no decision, so it has no pause. `sendControlMessage` the stored decision; then `sendControlMessage` `transferPause` with the newest own reason when an own pause is in force, because a pause that started without a session was never sent. → `paused` when a pause of either side is in force, otherwise `receiving` |
| `waitingForSender` | `entryRestart` on the newly bound session, before its `transferResumeRequest` | With a count above the entry's: when the new `sizeBytes` in place of the entry's would make the size sum pass 2^53 - 1 (7 item 3), `endTransfer(failed, limitExceeded, transfer error limitExceeded)`; otherwise `deletePartFiles` with the entry, `commitJournal` [`entryRestartApplied`], `emitTrace` `entryRestarted`; a pending request for the entry ends. Otherwise nothing (7.13 step 3) |
| `waitingForSender` | `transferResumeRequest` | The sender's pause reasons are cleared, because the sender sends them again after this request (7.3 step 6); `checkPartialEntries` with every entry without an outcome that has a verified chunk, unless a check is outstanding → `resuming` |
| `waitingForSender` | `timerFired` `retention` | `endTransfer(failed, transferExpired)` |
| `waitingForSender` | `timerFired` `retentionPersist` | `commitJournal` [`retentionConsumed`] with the total up to the input; `startTimer` `retentionPersist` (60,000) |
| any but terminal and `ending` | `stopping` | While retention time runs: `commitJournal` [`retentionConsumed`] with the total up to the input |
| `resuming` | `partialEntriesChecked` | `forgetLostEntries`; when `storageUnavailable` is in force and the latest `storageStateChanged` said available, `commitJournal` [`pauseChanged`] without it; the pending completion batch is dropped and `cancelTimer` `entryBatch`, because the pages report those outcomes; `sendControlMessage` `transferPause` with the newest own reason when an own pause is in force; the `resumeState` pages (7.3 step 9); `emitTrace` `transferResumed`; `sendControlMessage` `entryRestartRequest` for each pending request; `finishIfComplete`. → `paused` when a pause of either side is in force, otherwise `receiving` |
| `receiving`, `paused` | `sessionOpened` for stream n of 1 to 3 | n at or above the agreed maximum: `sendControlMessage` `error` `limitExceeded` without `transferIdentifier`, `closeSession` (`graceful`, `refused`) (7.3 step 11). Otherwise an older session of stream n gets `closeSession` (`abort`, `superseded`) and `closeBatch` n |
| `deciding`, `waitingForSender`, `resuming` | `sessionOpened` for stream 1 to 3 | `closeSession` (`abort`, `superseded`) |
| `deciding`, `waitingForSender`, `resuming` | `chunkStarted` | `closeSession` (`abort`, `protocolViolation`) for its session: no chunk comes before the decision or the last `resumeState` page |
| `receiving`, `paused` | `manifestBatch` | First index above the next expected: `endTransfer(failed, malformedMessage, transfer error malformedMessage)`. Entries below the next expected are repeats and are dropped; the checks and outputs below concern the new entries only. A batch with no new entry and no new completion (`manifestComplete` false, or the manifest complete already): no output. File sizes past 2^53 - 1: `endTransfer(failed, limitExceeded, transfer error limitExceeded)`. A clipboard transfer past its offered totals or the limits of section 8: `endTransfer(cancelled, limitExceeded, transferCancel limitExceeded)` (7.11 step 6). Otherwise `commitJournal` [`manifestEntriesReceived`] with the new entries, `emitTrace` `manifestBatchReceived` (`entryIndex` of the first new entry, or the next expected index when no entry is new; `batchEntryCount` the number of new entries), `createEntry` for each new entry; with `manifestComplete`, each chunk that waits for an entry that is not listed gets `closeSession` (`abort`, `protocolViolation`) for its session (section 5); then `finishIfComplete` |
| `waitingForSender`, `resuming`, `receiving`, `paused` | `entryCreated` | `created`, directory: `commitJournal` [`entryOutcomeRecorded` verified with its `savedRelativePath`], `emitTrace` `entryCompleted`, and after the commit `addCompletion`. `created`, file: each chunk waiting for it gets `setChunkDisposition` as for `chunkStarted`. `pathRejected` or `fileTooLargeForDestination`: `failEntry` with it; waiting chunks get `discard`. `insufficientStorage` or `storageUnavailable`: `addPause` with it; waiting chunks get `discard` |
| `receiving`, `paused` | `chunkStarted` | `setChunkDisposition`, the first that applies: `discard`, unacknowledged, while a storage pause is in force or the entry has a pending restart request; `discard`, acknowledged later, when the entry has an outcome; `wait` when the entry is not listed, or not created yet by this machine instance, in which case `createEntry` follows unless one is outstanding (`DestinationFileStore` opens a `.wdtpart` file that exists, so `createEntry` after a restart is safe); `wait` when the chunk has passed `chunkVerified` in a batch whose flush and commit have not finished, until that batch's result (`closeBatch`), so a second copy never writes over bytes that a flush is making durable under the first copy's digest; `compare` when the chunk's verification is committed; `write` |
| `receiving`, `paused` | `chunkVerified` | A `write` chunk: `emitTrace` `chunkVerified`; its digest failure count is cleared (its write failure count when its batch commits, 7 item 6); it joins stream n's open batch. A `compare` chunk, or a chunk of an entry with an outcome: it joins the batch. A chunk discarded unacknowledged: nothing. When the batch was empty: `startTimer` `acknowledgementBatch` n (250). When it now holds 16 MiB or more of chunk data, or 32 chunks: `closeBatch` n |
| `receiving`, `paused` | `chunkFailed` | `digestMismatch`: count + 1; at 1 and 2, `sendControlMessage` `chunkRejection` `digestMismatch` on its session and `emitTrace` `chunkRejected`; at 3, `failEntry(entry, digestMismatch)`, then the chunk joins its stream's open batch as a chunk of an entry with an outcome, with its length derived from the manifest (section 5), and the batch rules of `chunkVerified` follow: `startTimer` `acknowledgementBatch` n (250) when the batch was empty, `closeBatch` n when it now holds 16 MiB or more of chunk data, or 32 chunks. `writeFailed`: count + 1; at 1 and 2, as before with `writeFailed`; at 3, `addPause(storageUnavailable)` (7.6 step 5). `insufficientStorage`, `storageUnavailable`: `addPause` with it. `differsFromVerified`: `commitJournal` [`entryRestartRequested` `sourceChanged`], `sendControlMessage` `entryRestartRequest` (7.5 step 2) |
| `deciding`, `waitingForSender`, `resuming`, `receiving`, `paused`, `ending` | `filesFlushed`, `journalCommitted` | `flushed` or `committed`: the continuation of the procedure that issued it (`decide`, `closeBatch`, `failEntry`, publishing, `stopRetention`, `endTransfer`). Other results: in `ending`, `insufficientStorage` or `storageUnavailable` gives `startTimer` `freeSpaceCheck` (10,000) while fewer than 90 retries of this commit have failed (section 8), and the receiver announces nothing until a retry commits; after the 90th failed retry, and for `failed`, `endTransfer` completes as after `committed`, which announces an unrecorded outcome (7.5 step 9); for a batch, as `closeBatch` says; for any other commit in `waitingForSender`, `resuming`, `receiving` or `paused`, `insufficientStorage` or `storageUnavailable` gives `addPause` with it, the commit's records are committed again with a new `commitJournal` when that pause lifts, and its continuation waits for that commit; every other case, `deciding` included, gives `endTransfer(failed, internalError, transfer error internalError)` |
| `receiving`, `paused` | `timerFired` `acknowledgementBatch` n | `closeBatch` n |
| `receiving`, `paused` | `entryEndBatch` | For the entries without an outcome or a recorded end: a `sizeBytes` other than the manifest's, after restarts: `endTransfer(failed, malformedMessage, transfer error malformedMessage)`. Otherwise `commitJournal` [`entryEndRecorded`, one per entry], `emitTrace` `entryEnded` for each, and `computeEntryDigest` for those with all chunks verified |
| `waitingForSender`, `resuming`, `receiving`, `paused` | `entryDigestComputed` | Equal to the recorded end: `publishEntry`. Different, the first time for the entry: `commitJournal` [`entryRestartRequested` `entryDigestMismatch`], `sendControlMessage` `entryRestartRequest` (7.2 step 4). Different again: `failEntry(entry, entryDigestMismatch)` |
| `waitingForSender`, `resuming`, `receiving`, `paused` | `entryPublished` | With a path: `commitJournal` [`entryOutcomeRecorded` verified], `emitTrace` `entryCompleted`, and after the commit `addCompletion`. `insufficientStorage` or `storageUnavailable`: `addPause` with it; the entry is published again when the pause lifts. Another code: `failEntry` with it |
| `receiving`, `paused` | `timerFired` `entryBatch` | `sendControlMessage` `entryCompletionBatch` with up to 64 pending entries; `startTimer` `entryBatch` (250) when more remain; `finishIfComplete` |
| `receiving`, `paused` | `entryUnavailable` | `emitTrace` `entryUnavailable`, `failEntry` with its reason |
| `resuming`, `receiving`, `paused` | `transferPause` or `transferContinue` from the sender past the pause message rate (section 8) | `endTransfer(failed, limitExceeded, transfer error limitExceeded)`. Every such message in these states counts; the other rows for the two messages apply only within the rate |
| `resuming`, `receiving`, `paused` | `transferPause` from the sender | `commitJournal` [`pauseChanged`], `emitTrace` `transferPaused` (`sender`, its reason); in `receiving` and `paused`, `closeBatch` for each stream when no pause was in force before, → `paused`; `resuming` keeps its state |
| `resuming`, `paused` | `transferContinue` from the sender | When the sender's pause is in force: `commitJournal` [`pauseChanged`], `emitTrace` `transferContinued` (`sender`); in `paused` with no pause left → `receiving` |
| `waitingForSender`, `resuming`, `receiving`, `paused` | `userCommand` `pause` | When the user's pause is not in force: `addPause(userRequested)`. Otherwise no output |
| `waitingForSender`, `resuming`, `paused` | `userCommand` `continue` | When the user's pause is in force: `removePause(userRequested)`. Otherwise no output |
| `waitingForSender`, `resuming`, `paused` | `timerFired` `freeSpaceCheck` | `checkFreeSpace` |
| `ending` | `timerFired` `freeSpaceCheck`, after a commit of `transferEnded` that failed for storage | `commitJournal` [`transferEnded`] again; a timer left from an earlier storage pause gives nothing |
| `ending` | `userCommand` `cancel` while a commit of `transferEnded` waits for its retry | `cancelTimer` `freeSpaceCheck`; `endTransfer` completes as after `committed`, with the outcome it was ending, not a cancel: the commit is what failed, not the transfer |
| `waitingForSender`, `resuming`, `paused` | `freeSpaceChecked` | `emitTrace` `storageChecked`. When `availableBytes` is at least `bytesStillToAllocate` + 128 MiB: `removePause(insufficientStorage)`; otherwise `startTimer` `freeSpaceCheck` (10,000) |
| `waitingForSender`, `resuming`, `receiving`, `paused` | `storageStateChanged` | The latest value is kept. `available` false: `addPause(storageUnavailable)`. True while `storageUnavailable` is in force, outside `resuming` (whose check serves it): `checkPartialEntries` with every entry without an outcome that has a verified chunk, unless a check is outstanding |
| `waitingForSender`, `paused` | `partialEntriesChecked` after storage returned | No entry lost: `removePause(storageUnavailable)`. Otherwise `forgetLostEntries` and `commitJournal` [`pauseChanged`] without `storageUnavailable` and without `transferContinue`; in `paused` then `closeSession` (`abort`, `superseded`) for the control session and `loseControl`, so the sender resumes and `resumeState` reports the actual state (7.6 step 4) |
| `waitingForSender`, `resuming`, `receiving`, `paused` | `userCommand` `cancel` | `endTransfer(cancelled, its reason, transferCancel)`; the `transferCancel` is sent only when a control session is open (7.5 step 7) |
| `receiving`, `paused` | `sessionClosed` of stream n of 1 to 3 | `emitTrace` `sessionClosed`, `closeBatch` n |
| `receiving`, `paused` | `transferOffer` again | `sendControlMessage` the stored decision |
| `deciding`, `resuming`, `receiving`, `paused` | `entryRestart` | `error` `unexpectedMessage` (7.13 step 3) |
| `resuming`, `receiving`, `paused` | `transferResumeRequest` on a session that has already sent one | `error` `unexpectedMessage` |
| any but terminal and `ending` | `networkChanged` | `emitTrace` `networkChanged` |

Memory check for the legacy flavor (D-64 consequence; budget of TRANSFER_RELIABILITY.md section 8: 24 MiB on legacy Android, 64 MiB on desktop). Worst case with four streams:

| Item | Kotlin (legacy and modern) | Rust |
|---|---|---|
| Record queues: 4 streams, 2 directions, records of up to 64 KiB | 16 records each: 8 MiB | 64 records each: 32 MiB |
| Segment and cipher buffers of reader, writer and stream worker | about 0.75 MiB | about 0.75 MiB |
| Journal page cache (SQLite `cache_size` capped at 2 MiB) | 2 MiB | 2 MiB |
| Manifest batches in memory (two, each at most 500 entries and 65,518 bytes of JSON) | about 0.5 MiB | about 0.5 MiB |
| Total | about 11.3 MiB, within 24 MiB | about 35.3 MiB, within 64 MiB |

With the 64-record queues of the earlier design, the Kotlin queues alone would hold 32 MiB and break the legacy budget. Kotlin therefore uses queues of 16 records in both directions, which still buffer 1 MiB per direction and stream, about 200 ms at the 5 MiB/s per stream measured on the API 19 emulator (spike S3). CROSS_LANGUAGE_NETWORKING.md section 4 carries the capacities. The unacknowledged window (128 MiB) is data on the wire and on disk, never in memory (7 item 5).

Vector format (`docs/protocol/vectors/reliability/*.json`): an object with `vectorSet` `reliability`, `name`, `role` (`sender` or `receiver`), `configuration` (the table above) and `steps`: an array of objects, each with one `input` and the `expectedOutputs` of that step, in order. Inputs and outputs are objects with a `kind` member (the names in the tables above) and the fields listed there, nothing else. Control messages and journal records inside them are compared as parsed JSON values. The first step's input is `started`; a vector that needs a later state starts from `started` with records. Session-level behaviour (pairing, trust, discovery, clipboard requests, phone alerts) has its own scenario format (`docs/protocol/vectors/README.md`, `scenarios/`).

### 7.15 Trace

Both implementations write the same JSON-lines trace of each transfer (TRANSFER_RELIABILITY.md section 6), one object per line, valid against `trace-event.schema.json`. A trace line has no fields beyond the schema; file names, paths, keys and message text never appear. `reason` is allowed only on the events whose reason values the table lists (`sessionClosed`, `chunkRejected`, `entryRestarted`, `entryUnavailable`, `transferPaused`, `transferCancelled`), and only with those values, so no exception text or path reaches a trace.

Fields: `monotonicMilliseconds`, `epochMilliseconds`, `implementation` (`kotlin` or `rust`) and `event` on every line; then, as the event requires, `transferIdentifier`, `streamIndex` (0 for the control session), `entryIndex`, `batchEntryCount` (the entries of one manifest batch, 0 to 500), `chunkIndex`, `byteCount` (the chunk length), `chunkCount`, `availableBytes`, `verifiedEntryCount`, `failedEntryCount`, `restartCount`, `decision`, `pausedBy` (`sender` or `receiver`), `reason`, `failureKind` (4.2 rule 6; only on `sessionClosed`), `errorCode` (section 9; only on `sessionClosed`, `entryFailed` and `transferFailed`), `attempt` and `delayMilliseconds`.

| Event | Written by | Required fields |
|---|---|---|
| `sessionOpened` | the driver (7.14), sender: TCP connection established; receiver: session bound to the transfer (4.9) | `streamIndex` |
| `handshakeCompleted` | the driver of both, after the `deviceHello` exchange (receiver: at binding) | `streamIndex` |
| `sessionClosed` | both, also for a connect attempt that failed (`connectFailed`) | `streamIndex`, `reason`: `completed`, `duplicateSession`, `superseded`, `refused`, or a `TransportFailure` name (`silenceTimeout`, `writeStall`, `peerClosed`, `connectionRefused`, `unreachable`, `connectionReset`, `networkLost`, `protocolViolation`, `unexpected`); optional `failureKind` and `errorCode` |
| `offerSent`, `offerReceived` | sender, receiver | `transferIdentifier` |
| `decisionSent`, `decisionReceived` | receiver, sender | `transferIdentifier`, `decision` |
| `manifestBatchSent`, `manifestBatchReceived` | sender, receiver | `transferIdentifier`, `entryIndex` (first entry; a batch without entries carries the index its first entry would have; the receiver counts new entries only, 7.14), `batchEntryCount` |
| `chunkSent` | sender, when the ChunkEnd is written | `transferIdentifier`, `entryIndex`, `chunkIndex`, `streamIndex`, `byteCount` |
| `chunkVerified` | receiver | as `chunkSent` |
| `chunkRejected` | receiver when it sends `chunkRejection`, sender when it receives one | `transferIdentifier`, `entryIndex`, `chunkIndex`, `streamIndex`, `reason` (`digestMismatch` or `writeFailed`) |
| `chunkAcknowledged` | receiver when it sends the acknowledgement, sender when one first names the chunk | as `chunkSent` |
| `journalCommitted` | both | `transferIdentifier`, `chunkCount` (chunks recorded by the commit, 0 when none) |
| `entryEnded` | sender when it sends the entry end, receiver when it arrives | `transferIdentifier`, `entryIndex` |
| `entryCompleted` | receiver when it publishes the entry, sender when it learns `verified` | `transferIdentifier`, `entryIndex` |
| `entryFailed` | receiver when it records `failed`, sender when it learns it | `transferIdentifier`, `entryIndex`, `errorCode`: one of the `entryErrorCode` values of `common.schema.json`, those that `entryCompletionBatch` carries |
| `entryRestarted` | both, when a restart is committed or applied, or progress is lost locally | `transferIdentifier`, `entryIndex`, `reason` (`sourceChanged`, `entryDigestMismatch` or `partialDataLost`), `restartCount` |
| `entryUnavailable` | sender when it sends it, receiver when it arrives | `transferIdentifier`, `entryIndex`, `reason` |
| `transferPaused`, `transferContinued` | both, for either side's pause | `transferIdentifier`, `pausedBy`; `transferPaused` also `reason` |
| `reconnectScheduled` | sender | `transferIdentifier`, `attempt`, `delayMilliseconds` (with jitter) |
| `reconnectSucceeded` | sender | `transferIdentifier` |
| `transferResumed` | sender at the last `resumeState` page, receiver when it sends it | `transferIdentifier` |
| `storageChecked` | receiver | `transferIdentifier`, `availableBytes` |
| `networkChanged` | both | none |
| `transferCompleted` | both | `transferIdentifier`, `verifiedEntryCount`, `failedEntryCount` |
| `transferCancelled` | both | `transferIdentifier`; `reason` when a `transferCancel` carried it |
| `transferFailed` | both | `transferIdentifier`, `errorCode` |

Each side writes exactly one terminal event (`transferCompleted`, `transferCancelled` or `transferFailed`), as the last line of the transfer; after a crash, "Runs and crashes" below applies. A declined, busy or insufficient-storage decision gives `transferFailed` with `transferDeclined`, `busy` or `insufficientStorage` on both sides.

Runs and crashes. A run is one life of a side's process. Each run writes its own trace of the transfer: a process that starts with the transfer's journal records (`started` with records, 7.14) begins a new trace, and the side's history of the transfer is its traces in run order. The writer hands each line, with its newline, to the operating system in one write before the next line, and never syncs the trace to storage, so a killed process loses no line it has written, while a power loss or a full disk can lose the last lines of a run and cut its last line short. A run that ends before the transfer does (a crash, a kill or a `stopping`) writes no terminal event and no marker. `monotonicMilliseconds` may start again in a new run, so checkers order lines by position, never by time. A checker of a side's history:

- drops the last line of a run when it does not end with a newline (a cut line); every other line must be valid against the schema;
- requires at most one terminal event per run, as that run's last line. A later run may write a terminal event again: on the sender, whose `endTransfer` does not wait for its commit, a crash can lose that commit, and the sender then learns the same outcome again from the receiver's outcome record (7.3 step 8); the receiver commits `transferEnded` before its terminal event (7.14), so it repeats one only after it announced an unrecorded outcome (7.5 step 9, second case). The last terminal event of the history is the side's outcome. Both sides agree on it except in the two cases of 7.5 step 9. The receiver's user sees an unrecorded outcome with the warning that it was not saved and may return as unfinished after a restart;
- reads a history whose last run ends with a terminal event as complete, and one whose last run has none as unfinished. An unfinished history is not invalid: it fails only a check that expects the transfer to have ended (the lab's I3 and I6, TRANSFER_RELIABILITY.md).

## 8. Limits and timeouts

Periods. Every period below runs on the monotonic clock and is half-open, unless its rule says otherwise: a period of d milliseconds that starts at s covers the times from s to before s + d. At s + d it has ended, and an event at that moment counts as after it. A rate over a window counts the events less than the window before the new one.

| Item | Limit |
|---|---|
| Control JSON | 65,518 bytes, nesting depth 8 (1.3) |
| Discovery payload | 1,200 bytes |
| Discovery replies | 1 per source address per second, 20 per second in total, only to the local subnet (section 3) |
| Live peer list | 256 peers, 4 fingerprints per source address |
| Capabilities | 32 values, each 1 to 64 characters |
| Device name | 1 to 64 code points |
| `operatingSystemVersion`, `applicationVersion` | 1 to 64 bytes each |
| `deviceHello` | 4,096 bytes |
| Top-level items per offer | 10,000 (`itemCount`); `items` lists the first 100 |
| Offer `title` | 1 to 256 bytes |
| Entries per transfer | 10,000,000 |
| Total size of a transfer | sum of file `sizeBytes` at most 2^53 - 1, checked arithmetic (7 item 3) |
| Manifest batch | 500 entries or the control JSON limit, whichever comes first (section 6 cross-field rule 4). Both bind: with paths of ordinary length the byte limit ends a batch first, and 500 entries fit only with very short paths and sizes |
| `entryEndBatch` and `entryCompletionBatch` | 64 entries; sent every 250 ms or every 64 entries |
| Acknowledgement batch (7.1) | One per stream; it closes at 16 MiB of chunk data, at 32 chunks, or 250 ms after its first verified chunk (version 1 values, 7.10) |
| Unacknowledged data per stream (7 item 5) | 32 MiB and 64 chunks, twice the batch |
| Parallel streams per transfer | 4 including the control stream; the sender starts with 2 (7.10); 1 for an untrusted sender (4.3) |
| Stream growth (7.10) | 4-second measuring windows; a new stream stays when the rate rises by at least 15% (version 1 values) |
| Concurrent sessions per peer | 8, both directions together, counted after the duplicate rules of 4.7 |
| Offers and pairing requests from unknown devices | 3 per minute per fingerprint, 10 per minute in total, counted together; a `pairingRequest` with a token valid on this device is not limited and not counted (4.8 rule 1) |
| Handshake phase | 10 seconds from the TCP connection until the peer's `deviceHello` (4.2) |
| Handshake frame | 5 seconds for each complete preamble or handshake frame |
| Handshake message lengths | Message 1 exactly 32 bytes, message 2 exactly 96 bytes, message 3 65 to 320 bytes; `connectionIntent` 1 to 256 bytes |
| Transport frame | 17 to 65,535 bytes |
| New connections per source address | 10 in any 10 seconds; more are closed at once (4.6) |
| Pending handshakes | 4 per source address, 16 in total; more are closed at once |
| Sessions from unknown devices | 1 per fingerprint, 4 in total |
| Binding of a `control` session from an unknown device | 10 seconds after the `deviceHello` exchange (4.3) |
| Pairing token | 120 seconds, single use; 26 base32 characters (16 bytes) |
| QR pairing URI | 512 bytes |
| Pairing attempt | 120 seconds from `pairingRequest` until the side has sent and received `pairingResult` (4.8) |
| Ping interval | 15 seconds without sending during a transfer, 30 seconds on idle and paused sessions |
| Silence timeout | 60 seconds without a complete received record during a transfer, 120 seconds on idle and paused sessions; partial frames do not count |
| Write stall | 60 seconds |
| Data stream without progress | 30 seconds while other streams of the transfer progress; the third stall in a row without an acknowledgement on the stream closes it for the rest of the run (7.4 step 5) |
| Pause messages from the peer | 60 `transferPause` and `transferContinue` together per transfer in any 60 seconds: a message less than 60,000 ms after the 60th such message before it ends the transfer with a transfer `error` `limitExceeded` (7.14). Counted in memory, so a restart starts the count again |
| Connect attempt | 5 seconds |
| Reconnect backoff | 1 second doubling to 30 seconds, ±20% jitter, reset after 60 seconds connected; none after a network change or an entry restart |
| Timed reconnect window | 15 minutes, then wait for discovery or the user (D-35 point 5); fixed |
| Resume retention on the receiver | 15 minutes of retention time (D-35 points 1 to 3); fixed, not a setting |
| Consumed retention time written to the journal | at least every 60 seconds, and when the receiver stops |
| Outcome records | 7 days by wall clock (D-35 point 4, 7.5 step 10) |
| Chunk digest failures | 3 per chunk, counted by the receiver in memory, then the entry fails with `digestMismatch` (7 item 6) |
| Chunk write failures (`writeFailed`) | 3 per chunk, counted by the receiver in memory, then the transfer pauses with `storageUnavailable` (7 item 6) |
| Entry restarts | 3 per entry (7.13) |
| Source read retries | 3 within 10 seconds |
| Free-space reserve | 128 MiB beyond the bytes still expected |
| Free-space check while paused for storage | every 10 seconds |
| Retries of a receiver `transferEnded` commit that failed for storage (7.14 `ending`) | every 10 seconds, at most 90 (15 minutes), then the outcome is announced unrecorded (7.5 step 9); the user can stop waiting earlier |
| Final move retries on Windows | up to 15 seconds with backoff |
| Path | 4,096 bytes, 128 components, each 1 to 255 bytes |
| `savedRelativePath` | 1 to 4,096 bytes |
| Clipboard transfer with `clipboardContentKind` `image` (7.11) | One file item and one entry, at most 16 MiB (16,777,216 bytes) |
| Clipboard transfer with `clipboardContentKind` `files` (7.11) | At most 1 GiB (1,073,741,824 bytes) of file data and 10,000 entries, files and directories together (D-71 point 5, owner answer Q-53) |
| `clipboardItem` with `contentKind` `files` (6) | `fileItemCount` 1 to 10,000; `fileItems` 1 to 20 |
| `clipboardItem` with `text` or `link` | within the control JSON limit (7.11 step 11) |
| Clipboard file request (7.11) | The matching `transferOffer` arrives within 30 seconds of `clipboardFilesRequest`; later offers are declined |
| Clipboard file requests served | 10 per minute per requester, one walk at a time per requester (7.11 step 2) |
| Contact photo in call events | JPEG of at most 32,768 bytes; at most 43,692 base64 characters |
| `phoneNumber` in `callStateChanged` | 1 to 256 bytes |
| `contactDisplayName` in `callStateChanged` and `phoneMessage` | 1 to 256 bytes, cut at a character boundary by the phone |
| `phoneMessage` (6.1) | `messageText` 0 to 16,384 bytes, cut by the phone at a character boundary with `textTruncated` set, and shorter when the message would pass the control JSON limit; `senderAddress` 1 to 256 bytes |
| `callCommand` `messageText` | 1 to 1,024 bytes, only with `replyWithMessage` |
| `detail` in `error` and `callCommandResult` | 1 to 1,024 bytes |
| Unacknowledged phone alerts (6.1) | 50 per computer, each kept at most 10 minutes, in memory only (D-73) |

## 9. Error codes

Every code belongs to one recovery class of `docs/testing/TRANSFER_RELIABILITY.md` section 4 (transient, needs the user, per entry, permanent). Both implementations keep this mapping in one place and test it. "Session" means a session-level `error` (6.2), which ends no transfer.

| Code | Meaning | Where it appears | Class |
|---|---|---|---|
| `versionUnsupported` | No common protocol version (preamble status `01`) | local outcome of the initiator | permanent |
| `untrustedPeer` | The trust check refused the session, or a trust change closed it (4.3) | session `error`, then close | permanent |
| `duplicateSession` | The session lost the duplicate rule (4.7) | session `error`, then close | transient |
| `pairingRejected` | Wrong, expired or used token (QR pairing) | `pairingResult` | permanent for the attempt |
| `sasMismatch` | A user said the codes differ | `pairingResult` | permanent for the attempt |
| `pairingTimedOut` | The pairing timer of 4.8 fired | `pairingResult` | permanent for the attempt |
| `transferDeclined` | The decision was `declined` | terminal outcome of both sides | permanent |
| `transferNotFound` | The receiver knows no such transfer for this peer (1.1) | transfer `error`; session `error` for a `transferData` session (7.3 step 11) | permanent |
| `transferExpired` | Retention ended (7.3 step 5), or a clipboard transfer outlived a restart (7.11 step 9) | transfer `error`; terminal outcome | permanent; the sender shows "send again" |
| `insufficientStorage` | Not enough free space | `transferDecision`; `transferPause` reason; terminal outcome after the decision | needs the user |
| `storageUnavailable` | The destination is gone or not writable | `transferPause` reason | needs the user |
| `fileTooLargeForDestination` | The file system cannot hold a file of this size | entry outcome | per entry |
| `pathRejected` | The path breaks 7.8 | entry outcome | per entry |
| `digestMismatch` | A chunk digest differs | `chunkRejection` reason; entry outcome after 3 failures | per entry |
| `entryDigestMismatch` | The entry digests differ | restart reason; entry outcome after the second mismatch | per entry |
| `partialDataLost` | Verified partial data is gone (7.3 step 9) | trace reason only | transient |
| `sourceChanged` | The source changed while it was sent | restart reason; `entryUnavailable` reason; entry outcome | per entry |
| `sourceDeleted` | The source is gone | `entryUnavailable` reason; entry outcome | per entry |
| `sourceUnreadable` | The source cannot be read | `entryUnavailable` reason; entry outcome | per entry |
| `limitExceeded` | A limit of section 8 was passed | session `error` for a session over the per-peer limit (transient); transfer `error` for a manifest over the entry limit or the total size limit, or a peer over the pause message rate (permanent); `transferCancel` reason (7.11) | see "Where it appears" |
| `rateLimited` | Over the rate of offers and pairing requests from unknown devices | session `error`, then close | permanent for that offer or attempt |
| `busy` | The device cannot serve this now | preamble status `02` (transient); `transferDecision` and `pairingResult` (permanent for that transfer or attempt) | see "Where it appears" |
| `unsupportedMessageType` | Unknown `type` (1.3) | session `error` | no outcome |
| `unexpectedMessage` | A valid message in the wrong place (1.3, 4.9) | session `error` | no outcome |
| `malformedMessage` | A message breaks its schema or a cross-field rule (6.2) | session or transfer `error` | permanent |
| `permissionDenied` | The destination refused this one entry | entry outcome | per entry |
| `callUnsupported` | A call message to a device without `callEvents` (6.1) | session `error` | no outcome |
| `cancelled` | The transfer was cancelled, or the user cancelled pairing | transfer `error` (7.3 step 8); `pairingResult` | permanent |
| `internalError` | An unexpected local failure | session or transfer `error`; entry outcome | permanent |

Entry outcomes use only `fileTooLargeForDestination`, `pathRejected`, `digestMismatch`, `entryDigestMismatch`, `sourceChanged`, `sourceDeleted`, `sourceUnreadable`, `permissionDenied` and `internalError`.

## 10. Security considerations

- Man in the middle: prevented by trust-on-first-use with SAS confirmation, or by QR pairing. The SAS gives a 1 in 1,000,000 chance per attempt for an active attacker, and every attempt needs a user confirmation. Pairing requests from unknown devices are rate limited (section 8), and a pairing attempt times out after 120 seconds.
- Downgrade: the version preamble is bound into the Noise prologue.
- Replay: Noise transport keys are fresh per session, and nonces are never reused.
- Hostile input: enforce every limit in section 8, sizes and message counts alike, before allocating memory. Reject malformed JSON, repeated member names, `null` values, non-integer numbers, unpaired surrogates and unknown record types. Never answer an `error` with an `error`. Verify digests before data is committed.
- Handshake: lengths are checked before decryption, deadlines count complete frames, non-canonical public keys and Diffie-Hellman results of 32 zero bytes are rejected at a fixed step (4.2). A key can still have a few canonical aliases (a public key plus a point of small order), and anyone can create new keys at no cost, so per-fingerprint limits are always backed by per-address and total limits (section 8). Any failure ends the connection without retry or state rollback. Unauthenticated connections are limited per source address and in total (section 8).
- Keys and secrets: private keys are wiped from memory after use and never appear in errors, logs or traces. Release builds never log the handshake hash, the SAS or the pairing token. The pairing token is compared in constant time (D-06 rule 7).
- QR codes: the grammar of 4.5 is strict, unknown parameters are ignored, the host must be a local address, the fingerprint is checked before message 3, and the name is display text only.
- Local network only: connections go only to the private and link-local IPv4 ranges of 4.6, whatever the source of the address, so a QR code posted in public cannot make a device contact an internet host. Discovery replies go only to the local subnet, and the live peer list is capped (section 3).
- Identifiers are scoped by peer (1.1). A trusted peer that learns or chooses a transfer identifier cannot cancel, resume or read the state of another peer's transfer: it gets `transferNotFound`.
- Trust is checked on every message, not only at the handshake (4.3). Removing a device or resetting the identity closes its sessions and drops what is queued for it at once.
- File system: path validation and name mapping in 7.8 and 7.9. Check free space before accepting an offer and again while receiving (7.6). Never replace an existing file (7.2).
- Unknown devices: a transfer from an unknown device runs on one session, and that device may later reconnect only to resume or cancel it (4.3). An unknown device must bind its session within 10 seconds. With only the pairing screen open, it may pair but not offer. "Trust this device" on an offer gives trust for transfers only, after both users saw the SAS; clipboard, presence and phone alerts need pairing (7 item 2).
- Names of trusted devices: for a fingerprint in the trust store, every UI shows the name of its trust store entry, never the `deviceName` of a discovery datagram, which anyone in the subnet can send under that fingerprint (section 3 rule 4).
- Partial files on shared storage: on Android API 19 to 28 a `.wdtpart` file in shared storage can be changed by other apps with storage access between sessions. The receiver checks it as 7.3 step 9 says and does not hash it again before publishing, because the same apps can change the published file afterwards; integrity covers the transfer up to the commit, not other local apps. MediaStore pending files on API 29 to 37 and app-private storage are not visible to other apps. Accepted risk, recorded in D-78.
- Names from peers: `deviceName`, `sourceDeviceName`, `displayName`, `title`, `senderAddress` and `contactDisplayName` may contain control and bidirectional formatting characters. Every UI shows them with those characters replaced, as plain text, never as markup. The pairing confirmation and the incoming request also show the fingerprint display form (section 2), so a copied name cannot pose as a known device.
- Privacy: Hidden sends nothing and keeps the listener closed, except while the pairing screen is open (4.6). Trusted only omits the device name. Message 2 carries no device details, so a device that only probes learns the fingerprint and nothing else (4.3). The fingerprint in beacons and in message 2 is stable and can be linked on one network. Rotating identifiers are a later improvement.
- Clipboard: items marked sensitive by the source OS are never sent. Clipboard items and clipboard transfers go only between devices trusted by pairing, within the limits of section 8, into a private cache, and prompt neither user (7.11). Copied files move only after a user on the receiving device asks for them. The receiver accepts a `files` transfer only as the answer to its own pending request. The source serves a request only from a trusted device that gets its clipboard items, and only for a copy that is still in its history (D-71). A link is opened, automatically or by the user, only after the receiver's own check (7.11 step 11).
- Phone alerts: caller numbers, contact names and message text travel only on presence sessions between devices trusted by pairing, and only when the phone's switch for that computer and the computer's subscription both allow it (6.1). The phone keeps unacknowledged alerts in memory for at most 10 minutes; the computer keeps its alert history in memory only (D-73).
- Logs and traces never contain message text, phone numbers, `senderAddress`, `contactDisplayName`, contact photos or clipboard text, and traces never contain file names or paths. Other text from a peer is logged only as a named field after cleaning (D-62). Traces allow `reason` only on the events whose reason values are listed (7.15), so no exception text reaches them. A peer-supplied `detail` of `error` or `callCommandResult` is logged only with control characters escaped, and is never shown in the UI.
- Accepted risks:
  - A compromised trusted device is in scope and is trusted. It can push clipboard items, including links that a receiver opens automatically after its own URL check when its setting says so (7.11 step 11), pull copied files without a prompt on the source (D-71), and send transfers that a receiver may accept automatically. Removing it from the trusted devices ends all of that at once (4.3).
  - The fingerprint in beacons and in handshake message 2 is stable, so a device can be recognised and followed on one network (see Privacy).
- No compression in version 1.

## 11. Conformance vectors (`docs/protocol/vectors/`)

Created in Phase 1 by `wdt-test-engineer` (WP-1.2) from this specification and the schemas. `docs/protocol/vectors/README.md` lists every vector file and the valid and invalid cases required for each schema. Both implementations run every vector in their JVM and Rust test suites, and the Kotlin vectors also run on the API 19 emulator through the `core/conformance` module (D-77).

1. Official Noise test vectors for `Noise_XX_25519_ChaChaPoly_SHA256`, copied with their license notice (MIT, noise-c).
2. SAS: handshake hash to six-digit code, including leading zeros; the RFC 5869 SHA-256 test cases first.
3. Records: hex encodings of every record type, plus malformed cases from section 5: a frame of 16 bytes, an unknown type, a Ping with a body, a ChunkEnd of 43 and 45 bytes, a DataSegment without payload, a segment that ends past 8 MiB, a chunk index at the entry's chunk count, a DataSegment that passes its chunk's length from the manifest (violation at that segment), and a DataSegment and a ChunkEnd with `entryIndex` 9,999,999 (waits for the entry) and 10,000,000 (violation). Stream order cases (7 item 5): a DataSegment with a gap or an overlap in `segmentOffset`, a DataSegment of a second chunk before the first chunk's ChunkEnd, a ChunkEnd whose `chunkLength` differs from the bytes received, and one whose length differs from the manifest, each `protocolViolation`.
4. Control messages: for every schema, the valid and invalid cases of the vectors README: missing fields, too long, wrong enum values, wrong presence of conditional fields, and each cross-field rule of section 6. A `deviceHello` and a `capabilitiesUpdate` with an unknown capability are valid, and the unknown capability is dropped (1.3). A `callCommand` with `silenceRinger` is malformed (D-76).
5. Discovery datagrams: valid and invalid, a valid datagram with an unknown capability (1.3), a `trustedOnly` payload with `deviceName` (invalid), an uppercase fingerprint (invalid), the reply rate of section 3 rule 2. In `scenarios/`, live list caps (rule 6): an unknown 257th peer and an unknown 5th fingerprint from one address add nothing, and a listed peer is still refreshed; a trusted 257th peer and a trusted 5th fingerprint replace the unknown entry heard longest ago (a tie goes to the lowest fingerprint), and add nothing when only trusted entries are listed; a datagram that passes both limits at once, decided by the address limit alone (a trusted fingerprint at an address of 4 trusted entries adds nothing although unknown entries are listed elsewhere); a listed fingerprint from a second address moves its entry, and into an address of 4 entries it moves only by replacing an unknown entry there, otherwise the entry stays and is not refreshed; one trusted fingerprint sent from 256 addresses in turn to a full list of unknown entries at distinct addresses holds one entry and replaces exactly one unknown entry; a goodbye from another address removes the entry; staleness per entry after a move. Replies (rule 2): the 21st query from distinct addresses within one second gets no reply; a query from outside the receiving interface's subnet gets none (rule 7).
6. Path rules: a table of accepted and rejected paths, with the expected error code. Link cases: a component that already exists as a symbolic link, junction or reparse point, as the final name and as a parent directory created by 7 item 3, each rejected with `pathRejected`.
7. BLAKE3 digests of reference chunks: empty, 1 byte, exactly 8 MiB, and 8 MiB plus 1 byte.
8. Resume: journal states and the expected `resumeState` messages, including pages (`resumeStateComplete`) that mix completed ranges, failed ranges and partial entries, a message of exactly the limit with `resumeStateComplete` true (one page), a partial entry too large for one page (its ranges cut), entries with all chunks verified but unpublished, restarted entries with no verified chunk, and the partial-data check of 7.3 step 9.
9. Entry digests: chunk digests and the resulting `entryDigest`, including the zero-byte file.
10. Name mapping: component and destination profile to the saved name, covering reserved names, forbidden characters, trailing dots, long components and case-insensitive collisions. Also: the bidirectional and invisible characters of 7.9 in both profiles (`invoice\u202Efdp.exe`); `CONIN$`, `conout$.log`, `COM\u00B9`, `lpt\u00B3.txt`; `CON .txt` and `nul.` (the trailing rule runs first); `COM10` and `CONSOLE` (not reserved); two directories `Photos` and `photos` in one transfer under `windowsCompatible` with their entries below. Collisions of `a.tar.gz`, `.bashrc`, `name.` (posix) and a directory `v1.2`, of a component of the destination's maximum length, and of `a.` followed by 253 `x` (an extension too long to count). Case: `ı.txt` against `I.txt` and `ß` against `ss` (no collision), `straße` against `STRASSE` (none), `ǅ` against `ǆ` and `K` (U+212A) against `k` (collision); reserved names in ASCII case only: `cOnIn$` (reserved), `conın$` with the dotless `ı` and `CONİN$` with the dotted `İ` (not reserved). Order with 7.8: a link at the mapped name (`pathRejected`), and a link at the first suffixed name (`pathRejected`).
11. Large offsets: DataSegment records and resume states with chunk indexes of 512 and above, up to 2^30 - 1 in an entry of 2^53 - 1 bytes (valid), and 2^30 and 2^32 - 1 (outside every entry, `protocolViolation`).
12. Reliability scenarios in `reliability/`, in the format of 7.14: event sequences for the transfer state machines and the expected outputs (TRANSFER_RELIABILITY.md, L1). They include acknowledgement batches closed by bytes, by count, by time and by a stream end (7.1); the per-stream window with full and short chunks (7 item 5); the stream growth rule with a kept stream, a rejected stream, discarded windows and a refused `transferData` session (7.10); the durability order of 7.14 rule 1. They also cover every row of the transition tables of 7.14: the receiver's decision paths (free space too small, `automaticAccept`, `decisionMade` with each decision and with `trustSender`, a cancel while deciding, a repeated offer before and after the decision); the default (an input that a state does not list; a transfer message in `deciding` and in `offering`, answered with `unexpectedMessage`; a message in flight after a pause, ignored); the backoff with `jitterPermille` 0, 200 and 400; the commit and flush identifiers after a restart; the failure counts of 7 item 6 (two rejections, then the entry failure or the storage pause; a count cleared by a verified chunk and by a lifted pause); every terminal transition; and a receiver that starts with the manifest complete and every outcome committed but no `transferEnded` (it ends completed at once; the vector ends with `transferEnded`, because the `transferCompleted` that answers a later resume comes from the driver's outcome records (7.3 step 8), not from the terminal machine, and is a case of item 24).
13. Frames and handshakes with fixed keys: the exact bytes of all three handshake messages and the first transport records for given static and ephemeral keys and payloads (CROSS_LANGUAGE_NETWORKING.md). Transport nonces from 0 to 2^64 - 2, and the refusal at 2^64 - 1 (`nonceExhausted`, section 5).
14. Hostile public keys (`noise/hostile-public-keys.json`, written by the architect on 2026-12-14): five canonical low-order inputs (`lowOrderKey`), seven non-canonical encodings of low-order values and three non-canonical aliases of ordinary values (`nonCanonicalKey`), one accepted control case from RFC 7748, and each input as the `e` of message 1 (responder fails at `ee` while writing message 2) and of message 2 (initiator fails at `ee` while reading message 2). WP-1.2 adds the cases that need encryption: a hostile static key inside message 2 (`es` on the initiator) and inside message 3 (`se` on the responder).
15. Handshake limits: message 1 of 31, 33 and 65,535 bytes, message 2 of 95 and 97 bytes, message 3 of 64 and 321 bytes, a transport frame of 16 bytes, a frame that arrives one byte at a time past its deadline, on both sides (the responder waiting for the preamble, message 1 and message 3; the initiator waiting for the preamble answer and message 2; each side waiting for the peer's `deviceHello` within the 10-second phase), and tampered messages 2 and 3 (tag flip, truncation, reordering, wrong prologue), each with its expected failure kind. A wrong prologue makes the initiator fail at message 2 on the wire; the message 3 case tests the responder alone, which must reject a message 3 made under another prologue; preamble cases of 4.1 (status `01`, also with a non-zero selected version (still `versionUnsupported`), `02` with selected version 0 and 1 (busy either way), a reserved status, non-zero reserved bytes, a selected version above the initiator's and of 0 with status `00`); a `deviceHello` whose `protocolVersion` differs from the preamble.
16. Clipboard: a valid `transferOffer` for each `clipboardContentKind`; invalid clipboard offers (`manifestStreaming: true`, a missing total, totals one past each limit, an `image` offer with two items), each with the expected `declined`; valid and invalid `clipboardItem` messages with `contentKind` `files` (21 listed items, `fileItemCount` 0 and 10,001, more listed items than `fileItemCount`, a `displayName` containing `/`, a folder with `sizeBytes`); valid and invalid `clipboardFilesRequest` messages. In `scenarios/`: the source's checks of 7.11 step 2 with each expected `transferCancel` reason, and a second request that supersedes the first; the receiver's decision table of 7.11 step 4, including a `files` offer that answers no request, one after the request timeout and one from another fingerprint. In `reliability/`: a manifest that passes the offered totals, with the expected `transferCancel` reason `limitExceeded`; clipboard sync turned off during a transfer (`userCommand` `cancel` with `clipboardSyncDisabled`); a receiver restart (`transferExpired`) and a sender restart (`transferCancel` `superseded`).
17. Phone alerts (D-73): valid and invalid `phoneAlertState` (an unknown command, a repeated command; an unknown extra field is valid and ignored, section 12), `phoneAlertSubscription`, `phoneMessage` (`messageText` of 0 and 16,384 bytes, 16,385 bytes, a missing `textTruncated`, `senderAddress` empty and of 257 bytes, a `messageIdentifier` that is not a UUID version 4) and `phoneAlertAcknowledgement`; `callStateChanged` with a contact name of 257 bytes and a photo of 43,693 characters; `callCommand` with `messageText` but not `replyWithMessage`, and `replyWithMessage` without it; scenarios in `scenarios/` for 6.1: nothing sent before the first subscription or while it is disabled; a kind that `phoneAlertState` does not share; a command outside `callCommandsAllowed`; kept alerts sent again on the next session and dropped as duplicates by the computer, which still acknowledges them; the 51st alert dropping the oldest; an alert older than 10 minutes dropped; a disabled subscription dropping the queue.
18. JSON rules (1.1, 1.3): a repeated member name at the top level and nested; names that are equal after unescaping (`{"a":1,"\u0061":2}`, and `type` next to `\u0074ype`); `null` for an optional field and for a required one; `1.0`, `1e3`, `1E3`, `-0` and `-1` for an integer, and `01` (a syntax error, `protocolViolation`); 2^53 as an integer; `"1"` for an integer and `"true"` for a boolean; an unpaired surrogate escape; a repeated name, a `null`, `1E3` and an unpaired surrogate inside an unknown member; nesting of 8 levels (valid) and 9 (`protocolViolation`), at the top level and inside an unknown member; a raw TAB in a string (`protocolViolation`); a body that is a JSON array; a missing or numeric `type`; an unknown `type` (`unsupportedMessageType`); an unknown member (ignored); a malformed `error` (handled as `internalError`, not answered).
19. Pairing (4.8), in `scenarios/`: QR success; wrong, expired and used tokens (`pairingRejected`, token still valid after a wrong one); SAS success in both confirmation orders; a mismatch from either side; a cancel from either side; the timeout on one side, before and after its result; `busy` for a second attempt; a `pairingResult` true before both confirmations; a `pairingConfirmation` in QR pairing; a session lost after one `trusted` true (one-sided trust); trust removed after a late `trusted` false; a request from an unknown device over the rate limit (`rateLimited`). Takeover and restore: a request with a valid QR token while an unanswered SAS attempt runs (takes over, the old initiator gets `busy`); the same while the local user has already confirmed (`busy`); a request without a token during an unanswered attempt (`busy`); a `pairingResult` false after trust was stored, for a peer that was trusted before the attempt (stays trusted, with its earlier trust source) and for one that was not (unknown again).
20. Trust and session purposes (4.3, 4.9), in `scenarios/` except the decision's stream count, which is in `reliability/`: each row of the trust table, including the resume and cancel of a transfer from an unknown sender after the receiver's visibility changed to `trustedOnly`; the decision for an unknown sender (1 stream, and 4 with `trustSender` true); a `transferData` session from an unknown sender (`untrustedPeer`); a message of each kind on a session purpose that does not carry it (`unexpectedMessage`); a second transfer on a bound control session. Also: an unknown device with only the pairing screen open and visibility `trustedOnly` or `hidden`, sending `pairingRequest` (allowed) and `transferOffer` (`untrustedPeer`, closed); an unknown `control` session that sends nothing for 10 seconds after `deviceHello`, and one that is kept alive with Ping only (closed at 10 seconds); a device trusted from an incoming offer that opens a `presence` session (`untrustedPeer`). Revocation: the trusted device is removed while a presence session, a `control` session and a `transferData` session are open (all close at once, queued phone alerts are dropped, the unfinished transfer ends as cancelled with `userRequested`); each such session ends with `transferCancel` where a transfer is unfinished, then `error` `untrustedPeer`, then the close, and a message sent by the peer after the removal is not processed; the removed device reconnecting to resume (refused); "Reset identity" with sessions to two peers. Peer scoping (1.1): trusted B sends `transferCancel`, `transferResumeRequest` and a `transferData` session for the identifier of an `image` transfer that C runs with A (`transferNotFound` and `untrustedPeer` as for an unknown transfer, A's transfer unchanged, no `resumeState` to B); B sends a `transferOffer` with an identifier of A's outcome record (a new offer of B, A's record unchanged); two requesters that choose the same `clipboardFilesRequest` identifier at one source (two independent transfers).
21. Pause and continue (7.12): a pause by each side, pauses by both sides lifted in either order, a pause that survives a reconnect and a restart of each side, a storage pause that discards chunks without acknowledging them, the data streams closed during a pause.
22. Entry restarts (7.13): a source change found before a chunk and after the last chunk; a receiver request for `entryDigestMismatch` and for `sourceChanged`; a stale request; a restart message lost with its session and sent again after the next connect; the fourth change ending in `entryUnavailable`; a second entry digest mismatch failing the entry; an `entryRestart` after `transferResumeRequest` (`unexpectedMessage`); chunks and acknowledgements of the old entry arriving on a superseded session (ignored).
23. Manifest and stream races (7 item 3, section 5): a chunk of an entry that the receiver has not listed yet (the stream waits, then continues); a manifest that completes without that entry (`protocolViolation`); a manifest batch that skips an index (malformed); repeated batches after a resume. Size sum: a manifest whose file sizes add up to exactly 2^53 - 1 (valid), and to 2^53 with each size valid on its own, in one batch and across two batches and through an `entryRestart` that grows an entry, each failing with transfer `error` `limitExceeded`; two entries of 2^53 - 1 bytes, where an unchecked 64-bit sum would not overflow but the limit is passed.
24. Retention and outcome records (D-35, 7.3, 7.5): for each case listed in D-35 "Tests the owner asked for", one run that resumes just before 15 minutes of retention time and one just after; retention time that does not run while a session is open or the device sleeps; a repeated offer within and after 7 days; a resume of a completed, a cancelled, a failed and an unknown transfer, each with its answer from 7.3 step 8.
25. Cancel races (7.5): a cancel by each side with and without a session; crossing cancels; a sender cancel that meets `transferCompleted`; a sender cancel that is never answered within the timed window; a cancel of a pending clipboard request. Clipboard file requests (7.11 step 2): a second request from the same requester during a walk (the first gets `transferCancel` `superseded`); the 11th request within one minute (no answer, the requester's 30-second timeout ends it).
26. Storage (7.6, FU-72): a decision `insufficientStorage` with its byte fields and `transferFailed` on both sides; disk full during a write, a flush and a journal commit, with the pause, the 10-second checks and the continue once space returns, and re-sent data within the windows; `fileTooLargeForDestination` at pre-allocation for one entry while the others complete, with `entryFailed`; lost storage that returns with and without lost progress; three `writeFailed` rejections of one chunk.
27. Trace (7.15): one valid line for every event, and invalid lines (an unknown field, a missing required field, a wrong `reason`, a file name field); the terminal-event rule, with runs: a run without a terminal event followed by one that ends the transfer (complete), a last run without one (unfinished), a run whose last line is cut (dropped) and a cut line inside a run (invalid), a terminal event repeated by the next run (complete, the last one decides), and two terminal events in one run (invalid). A `reason` on an event that defines none, and a free-text `reason` on `sessionClosed`, are invalid.
28. Unknown capabilities (1.3, section 12): a datagram, a `deviceHello` and a `capabilitiesUpdate` that carry an unknown capability and a repeated known one, each valid with the unknown value dropped; a receiver that still applies the known capabilities of the same message.
29. QR codes and addresses (4.5, 4.6), in `qr/`. Grammar: a valid code with the parameters in another order; each parameter missing and repeated; an unknown parameter (ignored); `version=2` (newer version), also with `token` missing and with port 0 (other parameters are not checked); `version=0`, `version=01` and an empty `version` (invalid code); port 0, 65,536 and `0443`; an uppercase fingerprint and one of 63 characters; a lowercase token, one of 25 characters, one with `1` and one with a padding bit set (`...DPEH`, whose canonical form is `...DPEE`); every valid code uses a canonical token; a name of 64 code points (valid), 65 code points, with bad percent-encoding (`%G1`, a lone `%`) and decoding to invalid UTF-8; a URI of 512 bytes (valid) and 513 bytes; a path (`wdt://pair/x?...`), a fragment, another scheme and another host; a raw non-ASCII character; a host with a leading zero. Addresses: QR codes and manual addresses with hosts `10.0.0.1`, `172.16.0.1`, `172.31.255.254`, `192.168.1.10` and `169.254.3.4` (valid); `172.32.0.1`, `8.8.8.8`, `127.0.0.1`, `0.0.0.0`, `224.0.0.251`, `255.255.255.255` and the broadcast address of the local subnet (invalid code, no connection attempted).

## 12. Later extensions (not version 1)

- Relay rendezvous: not planned for v2.0 (D-30, which supersedes D-19).
- Quick Share compatibility is a separate protocol in its own module (D-18).
- Reply to an incoming text message from the computer: not in v2.0, wanted in a later version (owner answer Q-57, D-73 status note). Version 1 needs no change for it. A later version adds a capability that the phone announces, an optional field of `phoneAlertState` that says whether the phone sends such replies for this computer, and a new message from computer to phone with a result message. A version 1 computer ignores the capability and the field (1.3). A later computer sends the new message only to a phone that announces the capability and allows the reply, and a version 1 phone that receives it anyway answers `unsupportedMessageType`. The reply is not added as a value of `callCommandsAllowed` or of `callCommand` `command`, because a version 1 receiver treats an unknown value there as malformed (11 items 4 and 17). Its decision entry sets the names, fields and limits.
- The general rule for later versions: new optional fields, new capabilities and new message types are compatible with version 1, because version 1 ignores the first two and answers the third with `unsupportedMessageType`. A new field follows the JSON rules of 1.1 (no `null`, no number other than a plain integer, unique names, at most 8 levels), because a version 1 receiver checks them inside unknown members too (1.3). New enum values, changed limits and changed record layouts need a new protocol version and the preamble of 4.1.

## 13. Revision history

- 2026-12-22, WP-1.2e (D-78 status note, questions from the remaining vector sets): no message, field, schema or limit changed. The size sum check of 7 item 3 has its branches in 7.14: the receiver's `entryRestart` row and the sender's `restartEntry` end the transfer with `limitExceeded`. A repeated `manifestBatch` acts on its new entries only; one with no new entry and no new completion gives no output, and the trace carries the first new index, or the next expected one (7.14, 7.15). A flush or commit failure of a batch counts one write failure for each written chunk, a write count is cleared only when the chunk's verification is committed, and when any chunk reaches 3 the batch pauses with `storageUnavailable` and rejects none (7 item 6, 7.14 `closeBatch`); `compare` applies to committed chunks only (7.14 `chunkStarted`), and the partial entry check after a crash ignores chunks whose verification was not committed, which are sent again and written, not counted as lost progress (7.3 step 9, 7.14). After the security review: a second copy of a chunk whose first copy is verified but not committed waits for that batch's result, then gets `compare`, `write` or `discard` (7.14 `chunkStarted`, `closeBatch`). A trust removal or identity reset ends each session with the peer with `transferCancel` where needed, then `error` `untrustedPeer`, then the close; later messages are not processed (4.3, section 9, item 20). Periods are half-open on the monotonic clock: a pairing token read at 120,000 ms has expired, and the pairing timer fires at 120,000 ms (4.5, 4.8, section 8); a side whose pairing timer fires after its own result closes the session (4.8 rule 4). A `callCommand` for an unknown call, or a call in the wrong state, gets `outcome` `failed` (6.1 rule 4). "Reset identity" deletes every trust store entry and invalidates the shown pairing tokens (section 2, 4.3). A `pairingRequest` with a valid token is neither rate limited nor counted (4.8 rule 1, section 8). The UI names trusted devices from the trust store, and partial files on shared storage are not hashed again before publishing, an accepted risk (section 10).
- 2026-12-22, FU-77 (D-78 status note, from the WP-1.2c security review): no message, field or schema changed; one limit added. Discovery: the live list has one entry per fingerprint; a listed fingerprint from another address moves its entry; a datagram that passes both limits is decided by the address limit alone; the protection is stated as it is: unknown announcements only take free entries, and a spoofed goodbye can already remove any peer (section 3 rule 6, item 5). Sender: the third stall in a row without an acknowledgement on a data stream leaves it closed for the rest of the run and ends growth until the next reconnect (7.4 step 5, 7.14, section 8). New limit: 60 `transferPause` and `transferContinue` from the peer in any 60 seconds; the next one ends the transfer with `limitExceeded` (section 8, 6.2, section 9, 7.14). A receiver clears the sender's pause reasons on a repeated offer in `waitingForSender`.
- 2026-12-22, WP-1.2c (D-78 status note, gaps found by encoding the 7.14 tables as data): no message, field, schema or limit changed. 7.14 rules: outputs follow the row order exactly, traces included, and a `journalCommitted` `committed` that the state does not ignore gives its trace first; `cancelTimer` is written only for a running timer, several in the order of the timer name list; a pair of state and input matches at most one row (the sender's generic `networkChanged` row now lists its states); the messages answered with `unexpectedMessage` in sender `offering` and receiver `deciding` are listed; a condition governs every output of its row or procedure. Sender: a `journalCommitted` `committed` row (its trace only); `transferContinue` in `resuming`; `streamProgress` for streams 1 to 3 only, and a stalled data stream is closed, its chunks re-sent and the stream reopened; `growthStep` defines the counted window (at the end of every step: `sending`, no open waiting, no `streamReconnect` running, a ready chunk not started), the 115 percent test as `100 × B ≥ 115 × R` on window byte sums, and when a retired session closes; a continue starts growth from the streams still open (7.10 step 5). Receiver: a repeated offer in `deciding` gives no output; the third digest failure follows the batch rules of `chunkVerified`; the user pause and continue rows show their conditions. After the code review: every close of a data session by the machine (`closeIdleStreams`, a retired session, a user cancel) cancels that stream's `streamProgress` timer; `checkPartialEntries` is issued with an empty list too and answered at once; a trusted device that would pass a live list limit replaces the unknown peer heard longest ago (section 3 rule 6, item 5); the `transferCompleted` for a resume after the receiver's start-time completion comes from the driver (7.14, item 12); `growthWindow` restarts after every window, counted or not.
- 2026-12-22, WP-1.2b (D-78 status note, questions from the crypto vector sets): no message, field, schema or limit changed. The selected version byte matters only with status `00`; with `01` and `02` it is written as 0 and ignored (4.1). No valid chunk index is above 2^30 - 1, and a DataSegment past its chunk's manifest length is a violation at that segment, before it is written (section 5). Name mapping: the destination limit is per platform (255 UTF-8 bytes on Linux and Android, 255 UTF-16 code units on Windows), the BLAKE3 tag hashes the component as received, an extension has at most 16 code points by definition, so one split serves the length and the collision rules and a suffix always fits (7.9). Transport nonce 2^64 - 1 is never used: `nonceExhausted` ends the session as for `protocolViolation` (section 5). After the security review: 7.8 keeps received components within 255 bytes, so the length rule is reached only through the `_` after a reserved name, and the sender shortens names it rewrites for invalid UTF-8 (7.7 item 5, 7.9); `entryIndex` 10,000,000 or more in a DataSegment or ChunkEnd is a violation at once (section 5); deadline and prologue cases on both sides (11 item 15). Vector items 3, 10, 11, 13 and 15 extended.
- 2026-12-22, WP-1.2a (D-78, questions from the vector generator and its code review): no message, field or limit changed; the `pairingToken` pattern of `pairingRequest.schema.json` becomes `^[A-Z2-7]{25}[AEIMQUY4]$`. QR: `version` is checked right after the URI as a whole, and a value other than `1` gives "newer version" without checking any other parameter; the order of checks is fixed (4.5). `resumeState` paging: elements in entry order across all three arrays, ranges never split, greedy fill measured with `resumeStateComplete` false, and an oversized partial entry cut to a prefix of its ranges (7.3 step 9). Name mapping: `CON .txt` maps to `CON_ .txt`; the extension is the text from the last dot, directories have none, and a collision suffix that makes a component too long shortens its stem (7.7 item 5, 7.9). Manifest batches end at 500 entries or the byte limit, whichever comes first (section 8, memory check of 7.14). A receiver that starts with every outcome committed but no `transferEnded` ends completed at once, and a `transferEnded` commit that fails for storage is retried every 10 seconds, at most 90 times, before anything is announced; a user cancel stops the retries (7.14, section 8, 7.5 step 9 second case). Traces: one trace per run, one write per line, cut last lines dropped, a terminal event repeated after a crash, unfinished histories (7.15). After the code review: a pairing token has zero padding bits (4.5, section 6); reserved names ignore ASCII case only, collisions use Unicode 16.0 simple case folding, and the link check of 7.8 runs before each collision suffix (7.9). Vector items 8, 10, 12, 18, 27 and 29 extended.
- 2026-12-22, WP-1.1b (D-76 status note, research `docs/research/protocol-decoding-and-storage.md`): no message, field or limit changed. JSON is RFC 8259, so `01`, `NaN` and raw control characters are syntax errors; a string where an integer or a boolean belongs is malformed (1.1). The lexical pass tokenizes unknown members, compares names after unescaping and owns the depth rule; decoder settings for WP-1.3 and WP-1.4 (1.3). The Android write path per API level, without the relative chain, because no link can exist on Android shared storage (7.8). New JSON rule vectors (11 item 18); new fields of later versions follow 1.1 (12).
- 2026-12-22, WP-1.1 (D-76, D-77): final for implementation.
  - JSON rules (1.1, 1.3): integer range and form, no `null`, unique member names, unpaired surrogates, the four decoding steps, unknown enum values; schemas for every message, the discovery payload, `connectionIntent` and the trace (1.2).
  - Identity: the fingerprint text form is 64 lowercase hex characters (section 2, gap G4).
  - Discovery: one payload for all kinds, field limits, the reply rate, silent drops (section 3).
  - Preamble status bytes and version selection (4.1). Numbers of 4.2 and section 8 confirmed (FU-16): 5 seconds per frame, 10 connections per 10 seconds per address, 4 and 16 pending handshakes, 1 and 4 unknown sessions.
  - Trust table: resume and cancel of a transfer from an unknown sender; one stream for an untrusted sender (4.3). QR grammar (4.5). Pairing message order, the 120-second pairing timer and one-sided trust (4.8). Session purposes (4.9).
  - Record checks and the manifest wait (section 5).
  - Messages (section 6): `error` gains `transferIdentifier`; `transferOffer` gains `itemCount` and lists at most 100 items; `resumeState` gains `manifestEntryCount`, `restartCount` per partial entry and paging; `entryRestart` goes from sender to receiver only, with `restartCount`, and the new `entryRestartRequest` goes the other way; new `transferContinue`; `callCommand` loses `silenceRinger` (FU-28); every field limit set; cross-field rules; the `error` rules (6.2).
  - Transfers (section 7): stored decisions, cancel answers and races (7.5); D-35 applied to 7.3 steps 4 and 5, the cancel rules and the stored decisions, with outcome records that also keep failures; full destination and the per-entry outcome (7.6, FU-72); every `transferCancel` reason and the text item rule (7.11); pause and continue (7.12); entry restarts at a resume (7.13); the transfer state machine contract and the memory check (7.14, D-25, D-64); the trace (7.15).
  - Section 9 became a table with the recovery class of every code; new codes `pairingTimedOut` and `unexpectedMessage`. Section 11 got items 18 to 28.
- 2026-12-22, WP-1.1 code review (D-76 point 23): 7.14 completed with a configuration, the input `decisionMade`, state and transition tables per role with a default reaction, journal record fields, commit and flush identifiers, `jitterPermille`, value sets for `closeSession` and `connectFailed`, and the inputs and outputs `stopping`, `malformedMessageReceived`, `dataWritten`, `sourceInspected`, `entryDigestComputed`, `entryCreated`, `inspectSource`, `computeEntryDigest`, `requestDecision` and `createEntry`; the entry end follows the last acknowledgement (7 item 7); failure counts (7 item 6); the exact crash bound (7.1 item 5); `deviceHello` failures (4.3); custom keywords (1.2); trace fields `batchEntryCount`, entry codes in `entryFailed`, `failureKind` and `errorCode` only where listed (7.15); vector items 5, 12, 16, 17, 19, 20 and 29 assigned to folders, with QR grammar cases.
- 2026-12-22, WP-1.1 security review (D-76 points 16 to 22): identifiers scoped by peer (1.1, 4.9, 7.3, 7.11, 7.14); trust checked on every message, and removal or reset closes sessions at once (4.3); a 10-second binding deadline for unknown devices (4.3, section 8); the pairing-screen row allows pairing only, and trust from an offer gives no presence session (4.3, 7 item 2); connections only to private and link-local IPv4 addresses (4.5, 4.6); the checked size sum (1.1, 7 item 3); a QR request takes over an unanswered SAS attempt, and a failed attempt restores the earlier trust (4.8); the mandatory lexical pass (1.3); relative, link-free file creation (7.8); bidirectional characters, more reserved names and directory collisions (7.9); discovery list and reply caps (section 3); clipboard request rate (7.11); trace `reason` values (7.15); logging, display and accepted risks (section 10); vector items 5, 6, 10, 19, 20, 23, 25, 27 extended and 29 added.
- 2026-12-22 (D-73 status note, owner answer Q-57): a receiver ignores a capability it does not know (1), with vectors in 11 items 4, 5 and 17, and the reply to a text message from the computer is listed as a later extension (12). No message field changed.
- 2026-12-21 (D-73, owner request OR-9): phone alerts from several phones and incoming text messages: call and message identifiers (1), the capability `messageEvents` (3), four messages `phoneAlertState`, `phoneAlertSubscription`, `phoneMessage` and `phoneAlertAcknowledgement` (6), their rules in the new 6.1, three rows in section 8, a line in section 10 and vector item 17.
- 2026-12-21 (D-71, owner answers Q-50 and Q-51): a copy of files is announced by a `clipboardItem` with `contentKind` `files` and pulled with the new `clipboardFilesRequest` (6, 7.11). Section 8 got the `files` limits, the announcement limits and a request timeout, and sections 10 and 11 item 16 followed.
- 2026-12-21 (D-68, owner answer Q-48): `transferOffer` carries `clipboardContentKind` in place of `clipboardImage` (6), clipboard transfers got their own rules (new 7.11), with two rows in section 8, a line in section 10 and vector item 16.
- 2026-12-15 (FU-37, D-64, spike S3): stream start and growth (7 item 2, new 7.10), one chunk at a time per stream and a window per stream (7 item 5), acknowledgement batches per stream defined in bytes (6, 7.1), how the entry digest handles chunks out of order (7.2), and the matching rows of section 8. No record layout or message field changed.
- 2026-12-14 (FU-16, D-06 rules 1 to 9, D-08): handshake sizes, deadlines and failure handling (4.2), trust checks and `deviceHello` (4.3), listener and visibility (4.6), simultaneous connections (4.7), record layer minimums (5), limits (8), security considerations (10) and the hostile public key vectors (11).
- Before 2026-12-14: draft by the architect (Phase 0).
