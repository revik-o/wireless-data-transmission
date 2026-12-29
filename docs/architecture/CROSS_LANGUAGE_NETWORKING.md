# Kotlin and Rust networking: how the two implementations meet

Owner: `wdt-architect`. Decision D-26. Read together with `docs/protocol/PROTOCOL.md`. Revised on 2026-12-14 (FU-16, D-06 rules 2 and 3): the silence timeout counts complete frames, frame lengths are checked before the body is read, and handshake failures are final. Revised on 2026-12-15 (FU-37, D-64): spike S3 confirms the socket design; transfer streams add a stream worker beside the reader and writer (section 4, pitfall 15, section 10). Revised on 2026-12-22 (WP-1.1, D-76, D-64 status note): the JSON structure checks of PROTOCOL.md 1.3 (section 3), and Kotlin queues of 16 records to fit the legacy memory budget (section 4). After the WP-1.1 security review (D-76 points 20 and 22): the lexical pass is mandatory in both languages (section 3), and the local address check runs before every connect and on every accepted connection (section 4). Revised on 2026-12-22 (WP-1.1b, D-76 status note): decoder settings and the scope of the lexical pass (section 3). Revised on 2026-12-23 (WP-1.4a, D-81): Kotlin decodes and encodes control messages with its own strict JSON code instead of kotlinx.serialization (sections 2, 3 and 9). Revised on 2026-12-23 (FU-93, D-82): what a reader does while its queue is full (section 4, pitfall 16). Revised on 2026-12-24 (FU-97, D-83): the three ways to close (section 4). Revised on 2026-12-28 (FU-117 to FU-119, D-89): the hand-over queue, the reset at the end of a stranger's connection, shorter inbound queues for strangers, and how long the place of a stranger's session counts (section 4, pitfalls 17 to 19). Revised on 2026-12-28 (FU-123, D-90): a stranger's connection is aborted when the peer has ended first, and a zero linger after the end of the own direction does not reset on Windows (section 4, pitfalls 17 and 20). Revised on 2026-12-28 (FU-128, D-90, D-93): what the desktop does on Windows instead, and the small send buffer for strangers (section 4, pitfalls 17, 20 and 21).

## 1. The short answer

Kotlin sockets and Rust sockets never "mix" inside a program. They meet only on the network, and the network carries bytes, not objects. `java.net.Socket` on Android and `tokio::net::TcpStream` on the desktop are both thin layers over the same operating system sockets. A Kotlin peer and a Rust peer interoperate when both put exactly the bytes PROTOCOL.md defines on the wire, and both accept exactly those bytes.

So there is no FFI, no shared runtime and no language-specific serialization (no Java serialization, no bincode, no Kotlin-only or Rust-only formats). The wire carries only:

- fixed-size big-endian unsigned integers,
- length-prefixed frames,
- UTF-8 JSON with an exact schema,
- raw bytes (ciphertext, file data, digests).

Everything else in this document makes sure both sides produce and parse those bytes identically, behave identically on timeouts and failures, and are proven to do so before any UI exists.

## 2. Layers on both sides

```
Kotlin (Android and JVM)                          Rust (desktop)
TransferEngine, sans-IO state machine             TransferEngine, sans-IO state machine
ControlMessageCodec (own strict parser)           ControlMessageCodec (own scan, then serde_json)
RecordCodec (record types 0x01 to 0x05)           RecordCodec (record types 0x01 to 0x05)
NoiseTransport (BouncyCastle primitives)          NoiseTransport (snow)
FrameCodec (2-byte length + payload)              FrameCodec (2-byte length + payload)
FramedConnection on java.net.Socket               FramedConnection on tokio TcpStream + socket2
        \                                                  /
         --------------- TCP and UDP on the LAN -----------
```

Each layer has one responsibility and its own conformance vectors, so a mismatch is found in the lowest layer where it occurs.

## 3. Wire rules both implementations follow

| Topic | Rule | Kotlin | Rust |
|---|---|---|---|
| Byte order | Big-endian everywhere | `DataInputStream.readUnsignedShort`, `readInt`; `ByteBuffer` (big-endian by default) | `u16::from_be_bytes`, `u32::from_be_bytes`, `to_be_bytes` |
| Unsigned values | u16 and u32 fields are unsigned | `readUnsignedShort()`; u32 as `readInt().toLong() and 0xFFFF_FFFFL`; bytes as `byte.toInt() and 0xFF` | native `u16`, `u32`, `u64` |
| Offsets | 64-bit arithmetic | `Long`: `chunkIndex * CHUNK_SIZE_BYTES + segmentOffset` | `u64` |
| Frames | 2-byte length, then the payload; read until complete | `readFully` | `read_exact` |
| Writes | Header and payload in one buffer, one write, then flush | one `write` of the assembled array | one `write_all` of the assembled buffer |
| JSON field names | camelCase, unabbreviated | The wire name as a literal in the reader and the writer of each message | `#[serde(rename_all = "camelCase")]`; an enum with struct variants also needs `rename_all_fields = "camelCase"`, because `rename_all` on an enum renames only the variants (D-43) |
| Message type | `type` discriminator | `type` selects the reader of the message; the writer writes it first | `#[serde(tag = "type", rename_all = "camelCase", rename_all_fields = "camelCase")]` |
| Unknown fields | Ignored, after the lexical pass has checked them | A reader asks only for the members it knows | never use `deny_unknown_fields` on wire types |
| Optional fields | Omitted, never `null`; a received `null` is malformed (PROTOCOL.md 1.1) | The writer leaves the member out; the parser refuses `null` | `skip_serializing_if = "Option::is_none"` |
| Fields with defaults | Always written | The writer writes every field that has a value and knows no defaults | written by default |
| Numbers | Integers only, at most 2^53 - 1 | `Long` with a range check | `u64` with a range check |
| Text | UTF-8, NFC-normalized; byte limits measured after encoding | `Normalizer.normalize(text, Normalizer.Form.NFC)`, `encodeToByteArray().size` | `unicode-normalization` `nfc()`, `str::len` |
| Structure and lexical rules | One object, at most 8 levels deep, exactly one string `type`; a failure is `protocolViolation` (PROTOCOL.md 1.3 step 1). Repeated member names, `null`, numbers that are not plain integers up to 2^53 - 1 and unpaired surrogates make a known type malformed (1.3 step 3) | One strict parser is both the lexical pass and the decoder (D-81, D-76 point 22). It tokenizes unknown members too, compares names after unescaping and owns the depth limit, and the typed readers take their fields from the values it built. A reader never converts, so a quoted integer or boolean (`"1"`, `"true"`) is rejected (PROTOCOL.md 1.3). The body becomes text through a `CharsetDecoder` with `CodingErrorAction.REPORT` | The same pass in `wdt-protocol` before `serde_json` decodes. No `arbitrary_precision` or `unbounded_depth` feature anywhere in the dependency graph |
| Unpaired surrogate in a member name | The name equals no name of the protocol (PROTOCOL.md 1.3) | A `String` keeps the surrogate, so a plain comparison is right | A `String` cannot hold one: the scan marks the name as matching nothing, and never drops the surrogate and compares the rest |
| Answer to a malformed message | `type` and a readable `transferIdentifier` come from the pass (PROTOCOL.md 6.2 rule 5) | The parser reports which top-level names are repeated | The scan returns both members; the body is not parsed again with `serde_json` |
| Unknown `type` | `error` with `unsupportedMessageType`, not `malformedMessage` | Decode in two steps: read `type` from the JSON object, then decode the known message | Same two steps |

Two decode steps matter because a JSON library reports an unknown subtype and a broken message as the same kind of error. Reading `type` first keeps the error codes identical across languages.

The desktop IPC JSON between Rust and the Angular frontend (`wdt-ipc-contract`) follows the same rules for names, optional fields and numbers. Its generated TypeScript types show an optional field as `field?: T | null`: Rust never sends `null`, the frontend never writes it and reads optional fields with `??` or `?.` (D-49).

## 4. Sockets side by side

| Concern | Kotlin (`java.net`, coroutines) | Rust (tokio, `socket2`) |
|---|---|---|
| Threading model | Blocking sockets on `Dispatchers.IO`; one reader and one writer coroutine per connection. No NIO. Watchdogs run on a thread of their own (ARCHITECTURE.md section 5) | `TcpStream::into_split()`; one reader and one writer task per connection |
| Queues | `Channel(capacity = 16)` in both directions; `send` suspends when full. 16, not 64, so that four streams fit the 24 MiB legacy memory budget (PROTOCOL.md 7.14, D-64 status note). Inbound queue of a session from a device that was unknown at the responder check: `Channel(capacity = 1)` (D-89 point 4) | `tokio::sync::mpsc::channel(64)` in both directions. Inbound queue of a session from a device that was unknown at the responder check: `channel(16)` (D-89 point 4) |
| Frame buffers of a stranger's connection (D-89 point 4) | The array of a written frame has the size of its record, never 64 KiB in advance. The reader decrypts a frame into the array that it was read into and hands that array on: it copies a piece of at most 8 KiB into a small buffer and decrypts from there, so there is never a second array of 64 KiB for one record. The record goes on only after the tag has been checked. From the close request on, the reader lets go of its frame array and discards what arrives through a buffer of at most 8 KiB | Frames are allocated at their size already; the budget has room for two full frames for each connection |
| Place of a stranger's session, with a pairing token too (PROTOCOL.md section 5, "Closing a session", rule 6) | It belongs to the inbound stream that the consumer collects, not to the reader. The stream gives it back once: before it delivers the end, or in a `finally` when the consumer stops collecting or the session is dropped without a consumer. When the session is still open then, the `finally` first asks for the graceful close | It belongs to `SessionInboundStream`, not to `SessionReader`. The stream drops it when it yields the end, and otherwise with itself. Dropping the stream of a session that is still open first asks for the graceful close |
| Full inbound queue (PROTOCOL.md section 5, "Blocked delivery") | `Channel.send` suspends the reader coroutine. The watchers of trust changes, replacement, the closing deadlines, the end of pairing and writer failures are coroutines of the connection scope, so they cancel the suspended `send` as they would close the socket. The reader marks the `FrameClock` as blocked before `send` and starts it anew after it | One `select!` over the `send` and every event that the reader watches while it waits for a frame, without a timeout around the `send`. The frame deadline is set anew when the `send` returns |
| Queue after the end | After a trust change, a replacement or a requested close, the queue is cancelled (`Channel.cancel`), so the consumer gets no further record. After other ends it is closed (`Channel.close`) and drained first | The same: the receiver drops the queued records in the first case and drains them in the second |
| Stream worker (D-64) | On every stream that carries chunks, the reader and writer coroutines only frame, decrypt and encrypt. One more coroutine on `Dispatchers.IO` per stream hashes segments and reads or writes the file, and the connection's queues connect it to the reader and writer. No separate hashing coroutine | The reader and writer tasks only frame, decrypt and encrypt. One blocking worker per stream (`tokio::task::spawn_blocking` running a loop over the connection's queue) hashes and reads or writes the file. No file I/O or hashing inside an async task |
| Listen | `ServerSocket` with `reuseAddress = true` before bind | Unix: `SO_REUSEADDR` through `socket2` before bind. Windows: never set `SO_REUSEADDR` on the listener |
| Hand-over of an incoming session (PROTOCOL.md 4.6) | `Channel(capacity = 16)`. The coroutine of the connection keeps its place as a pending handshake until `send` has returned and gives it back in a `finally`. Never `trySend` | `mpsc::channel(16)`. The task of the connection keeps its permit until `send(...).await` has returned, then drops it. Never `try_send` |
| Local address check (PROTOCOL.md 4.6) | Before every connect, and on every accepted connection, on the 4 bytes of `Inet4Address.getAddress()`: only 10/8, 172.16/12, 192.168/16, 169.254/16, never a broadcast address | The same check on `Ipv4Addr::octets()`; the standard library's `is_private` and `is_link_local` may be used, with the broadcast check added |
| Connect | `Socket()`, then on API 21+ `network.bindSocket(socket)`, then `connect(address, 5_000)` | `tokio::time::timeout(5 s, TcpStream::connect(address))`; bind to the LAN interface address when several interfaces exist |
| Silence timeout | Counts complete frames, never bytes (PROTOCOL.md 4.2 and section 8). The reader records `System.nanoTime()` after each complete frame, and one watchdog coroutine per connection closes the socket when no frame has completed within the timeout, and never while the reader waits for room in its own queue; during the handshake it uses the frame and phase deadlines of 4.2. `soTimeout` is set to the same timeout only as a backstop, because it restarts on every partial read | One deadline per frame, fixed when the reader starts waiting: `tokio::time::timeout_at(frame_deadline, ...)` around reading the header and the body together; during the handshake the earlier of the frame and phase deadlines |
| Write stall | `java.net` has no write timeout: a watchdog coroutine closes the socket when a write runs longer than the stall timeout | `tokio::time::timeout` around every `write_all` |
| Nagle | `tcpNoDelay = true` | `set_nodelay(true)` |
| Keepalive | `keepAlive = true` (system intervals) | `TcpKeepalive::new().with_time(30 s).with_interval(10 s)` through `SockRef` |
| Close, graceful (PROTOCOL.md section 5, "Closing a session") | `Channel.close()` on the outbound queue; the writer writes what is left, then the last `error` if there is one, then `shutdownOutput()`. The reader reads and discards until end of stream, for at most 5 s after that, then `close()` | `close()` on the `mpsc` receiver of the outbound queue; the writer writes what is left, then the last `error` if there is one, then `shutdown()` on the write half. The reader reads and discards until end of stream, for at most 5 s after that, then drop |
| Close, revocation | `Channel.cancel()` on the outbound queue, so a later `send` throws `CancellationException`, which the session turns into its own "closed" result and never lets reach the caller. The write in progress ends, then the closing records of PROTOCOL.md 4.3, then as graceful | The queued records are dropped, the write in progress ends, then the closing records, then as graceful |
| Time limits of both | The watchdog of the write stall, with 5 s per record and 30 s in total after the request; it closes the socket, which unblocks the write | `timeout_at` around each write, with the earlier of the two limits; a write in progress gets them when the close is requested |
| Socket of a stranger after a graceful or a revocation close, or after the peer's end (PROTOCOL.md section 5 rule 8) | `setSoLinger(true, 0)`, then the last `close()`, whether the end of stream was read or the 5 s have passed. When the peer has ended first, without a `shutdownOutput()` before it (D-90 point 2). Verified on Linux only; WP-1.4c tests API 19. `setSendBufferSize(8192)` right after the responder check (D-93) | `set_linger(Some(Duration::ZERO))` before the last half is dropped, in the same two cases. When the peer has ended first, without a `shutdown()` before it (D-90 point 2). A send buffer of 8 KiB right after the responder check. On Windows the zero linger does not reset after a `shutdown()`. So the writer first waits until the peer's system has acknowledged everything, and only then calls `shutdown()`; without a certain yes within the 5 s it closes with the zero linger and no `shutdown()` (D-90, "Result of the probe"). On Linux the answer is always yes |
| Refusal in the preamble, status `01` or `02` (PROTOCOL.md 4.1 rule 4) | Write the 8 bytes, no `shutdownOutput()`. Read and discard within the limits of that rule, then `setSoLinger(true, 0)` and `close()` | Write the 8 bytes, no `shutdown()`. Read and discard within the same limits, then `set_linger(Some(Duration::ZERO))` and drop both halves. The same on Windows, where a zero linger resets while the own direction is open (measured, D-90 recipe 0) |
| Close, abort (protocol violation, replaced or failed session) | `setSoLinger(true, 0)`, then `close()`: sends a reset | `set_linger(Some(Duration::ZERO))` through `SockRef`, then drop |
| Cancellation | Cancelling the connection scope closes the socket, which unblocks the blocked read | Dropping the halves or aborting the tasks |
| UDP discovery | `MulticastSocket(47001)`, `joinGroup(InetSocketAddress, NetworkInterface)`, TTL 1, own beacons filtered by fingerprint | `socket2` UDP socket, `join_multicast_v4(group, interface)` per interface, `set_multicast_ttl_v4(1)`, own beacons filtered by fingerprint |
| Android only | `MulticastLock` while discovering; `ACCESS_LOCAL_NETWORK` on API 37; datagram sockets bound to the Wi-Fi network from API 22, TCP sockets from API 21 | - |
| Windows only | - | Ignore `ConnectionReset` on UDP receive (Windows reports ICMP port unreachable that way); per-interface multicast sending; firewall rule from the installer |
| Interfaces | Wi-Fi and Ethernet networks from `ConnectivityManager`; hotspot through `NetworkInterface` enumeration | All up, non-loopback interfaces; skip `docker*`, `veth*`, `br-*`, `vboxnet*`, `vmnet*`, `tun*`, `tap*`, `wg*` by default |
| Address family | IPv4 in protocol version 1 | IPv4 in protocol version 1 |

### Failure names

Both sides map platform errors to the same `TransportFailure` values, which also appear as `reason` in the `sessionClosed` trace event.

| `TransportFailure` | Kotlin | Rust `io::ErrorKind` |
|---|---|---|
| `silenceTimeout` | `SocketTimeoutException`, or the socket closed by the silence watchdog, which marks the connection before it closes it | `TimedOut`, or the frame deadline elapsed |
| `writeStall` | Watchdog fired | Write timeout elapsed |
| `peerClosed` | `EOFException` | `UnexpectedEof` |
| `connectionRefused` | `ConnectException` | `ConnectionRefused` |
| `unreachable` | `NoRouteToHostException` | `HostUnreachable`, `NetworkUnreachable` |
| `connectionReset` | other `SocketException` | `ConnectionReset`, `ConnectionAborted`, `BrokenPipe` |
| `networkLost` | Network callback reported the loss | Network change notice reported the loss |
| `protocolViolation` | Codec rejected the input | Codec rejected the input |
| `unexpected` | Any other exception; the trace keeps its class name | Any other error kind; the trace keeps its kind |

## 5. Code sketches

Sketches follow `docs/style/CODING_STYLE.md`: no comments, full names, builders and subscriptions. They show the shape; the real code lives in `android/core/session` and `desktop/crates/wdt-session`.

Kotlin:

```kotlin
const val FRAME_HEADER_LENGTH = 2
const val MAXIMUM_FRAME_LENGTH = 65_535
const val SILENCE_CHECK_INTERVAL_MILLISECONDS = 1_000L

class FrameReader(private val inputStream: DataInputStream, private val frameClock: FrameClock) {
    fun readFrame(allowedFrameLengths: IntRange): ByteArray {
        val frameLength = inputStream.readUnsignedShort()
        if (frameLength !in allowedFrameLengths) {
            throw ProtocolViolationException(frameLength)
        }
        val framePayload = ByteArray(frameLength)
        inputStream.readFully(framePayload)
        frameClock.recordCompleteFrame()
        return framePayload
    }
}

class FrameClock {
    @Volatile
    private var lastCompleteFrameAtNanoseconds = System.nanoTime()

    @Volatile
    private var isDeliveryBlocked = false

    fun recordCompleteFrame() {
        lastCompleteFrameAtNanoseconds = System.nanoTime()
    }

    fun pauseWhileDeliveryBlocks() {
        isDeliveryBlocked = true
    }

    fun restartAfterDelivery() {
        recordCompleteFrame()
        isDeliveryBlocked = false
    }

    fun nanosecondsSinceLastCompleteFrame(): Long =
        if (isDeliveryBlocked) 0L else System.nanoTime() - lastCompleteFrameAtNanoseconds
}

suspend fun closeOnSilence(socket: Socket, frameClock: FrameClock, silenceTimeoutNanoseconds: Long, silenceDetected: AtomicBoolean) {
    while (frameClock.nanosecondsSinceLastCompleteFrame() < silenceTimeoutNanoseconds) {
        delay(SILENCE_CHECK_INTERVAL_MILLISECONDS)
    }
    silenceDetected.set(true)
    socket.close()
}

class FrameWriter(private val outputStream: OutputStream) {
    fun writeFrame(framePayload: ByteArray) {
        require(framePayload.size <= MAXIMUM_FRAME_LENGTH)
        val frameBytes = ByteBuffer.allocate(FRAME_HEADER_LENGTH + framePayload.size)
            .putShort(framePayload.size.toShort())
            .put(framePayload)
            .array()
        outputStream.write(frameBytes)
        outputStream.flush()
    }
}

fun Throwable.toTransportFailure(): TransportFailure = when (this) {
    is SocketTimeoutException -> TransportFailure.SILENCE_TIMEOUT
    is EOFException -> TransportFailure.PEER_CLOSED
    is ConnectException -> TransportFailure.CONNECTION_REFUSED
    is NoRouteToHostException -> TransportFailure.UNREACHABLE
    is SocketException -> TransportFailure.CONNECTION_RESET
    else -> TransportFailure.UNEXPECTED
}

suspend fun writeWithinDeadline(socket: Socket, frameWriter: FrameWriter, framePayload: ByteArray, writeStallMilliseconds: Long) =
    coroutineScope {
        val writeDeadline = launch {
            delay(writeStallMilliseconds)
            socket.close()
        }
        try {
            frameWriter.writeFrame(framePayload)
        } finally {
            writeDeadline.cancel()
        }
    }
```

Rust:

```rust
pub const FRAME_HEADER_LENGTH: usize = 2;

pub async fn read_frame<Reader: AsyncRead + Unpin>(
    reader: &mut Reader,
    allowed_frame_lengths: RangeInclusive<usize>,
    frame_deadline: Instant,
) -> Result<Vec<u8>, TransportFailure> {
    timeout_at(frame_deadline, async {
        let mut length_bytes = [0u8; FRAME_HEADER_LENGTH];
        reader.read_exact(&mut length_bytes).await?;
        let frame_length = usize::from(u16::from_be_bytes(length_bytes));
        if !allowed_frame_lengths.contains(&frame_length) {
            return Err(TransportFailure::ProtocolViolation);
        }
        let mut frame_payload = vec![0u8; frame_length];
        reader.read_exact(&mut frame_payload).await?;
        Ok(frame_payload)
    })
    .await?
}

pub async fn write_frame<Writer: AsyncWrite + Unpin>(
    writer: &mut Writer,
    frame_payload: &[u8],
    write_stall_timeout: Duration,
) -> Result<(), TransportFailure> {
    let frame_length = u16::try_from(frame_payload.len()).map_err(|_| TransportFailure::ProtocolViolation)?;
    let mut frame_bytes = Vec::with_capacity(FRAME_HEADER_LENGTH + frame_payload.len());
    frame_bytes.extend_from_slice(&frame_length.to_be_bytes());
    frame_bytes.extend_from_slice(frame_payload);
    timeout(write_stall_timeout, writer.write_all(&frame_bytes)).await??;
    Ok(())
}

pub fn configure_session_socket(tcp_stream: &TcpStream) -> std::io::Result<()> {
    tcp_stream.set_nodelay(true)?;
    let keepalive = TcpKeepalive::new()
        .with_time(KEEPALIVE_IDLE_TIME)
        .with_interval(KEEPALIVE_PROBE_INTERVAL);
    SockRef::from(tcp_stream).set_tcp_keepalive(&keepalive)
}
```

`TransportFailure` implements `From<std::io::Error>` and `From<tokio::time::error::Elapsed>` with the table in section 4.

Both readers check the frame length against the range allowed at that point (each handshake message, or 17 to 65,535 bytes for transport frames) before they allocate or read the body. In Kotlin, `toTransportFailure` maps the `SocketException` of a socket closed by `closeOnSilence` to `SILENCE_TIMEOUT` when `silenceDetected` is set. Any failure during the handshake closes the connection with an abort and discards the handshake state (PROTOCOL.md 4.2 rule 5).

## 6. The same bytes, worked out

| What | Bytes on the wire |
|---|---|
| Frame with the 5-byte payload `hello` | `00 05 68 65 6c 6c 6f` |
| Initiator version preamble | `57 44 54 32 01 00 00 00` |
| Responder preamble, version 1 accepted | `57 44 54 32 01 00 00 00` |
| Discovery datagram header, announce | `57 44 54 44 01 01`, then the JSON payload |
| DataSegment header: entry 3, chunk 513, segment offset 65,506 | `02 00 00 00 03 00 00 02 01 00 00 ff e2` |

The last row writes at file offset 513 × 8,388,608 + 65,506 = 4,303,421,410, which needs 64-bit arithmetic. In Kotlin, `513 * 8_388_608` as `Int` overflows silently, so the codec reads every u32 into a `Long` first. These rows are also conformance vectors.

## 7. Verification ladder

Each step must be green before the next one is trusted.

1. Codec vectors in both languages: frames, records, every control message (parse, re-encode, compare as structures), discovery datagrams, the commitment and the SAS (PROTOCOL.md 4.4), BLAKE3, entry digests, name mapping.
2. Noise: the official vectors for `Noise_XX_25519_ChaChaPoly_SHA256`, the hostile public key vectors (`docs/protocol/vectors/noise/hostile-public-keys.json`, D-06 rule 1: same failure kind at the same step in both languages), the tamper tests of D-06 rule 2, then fixed-key handshake vectors. With given static keys, ephemeral keys and payload bytes, both implementations must produce byte-identical handshake messages and first transport records. `snow` supports fixed ephemeral keys for tests; the Kotlin implementation gets a test-only factory for the same.
3. Loopback interop in CI: `android/core/jvm-peer` and `wdt-cli` over `127.0.0.1` in all four pairings (Kotlin to Rust, Rust to Kotlin, Rust to Rust, Kotlin to Kotlin) on Ubuntu and Windows runners.
4. Fault lab: the same pairings under the faults of `docs/testing/TRANSFER_RELIABILITY.md`.
5. Emulators: the Android app on API 19 and API 37 against `wdt-cli` on the host. The emulator reaches the host at `10.0.2.2`; the host reaches the emulator through `adb forward tcp:47001 tcp:47001`. Multicast does not cross the emulator's NAT, so these tests connect by address.
6. Real devices on the owner's network at the checkpoints.

## 8. Debugging a mismatch

- Run both peers with `--trace <file>` and compare with `tools/transfer-lab/trace_diff.py`. It aligns the event streams and prints the first divergence.
- Capture with `tcpdump -i <interface> -w capture.pcap port 47001`. The preamble and frame lengths are readable without keys.
- Debug builds only: when `WDT_KEY_LOG_FILE` is set, both implementations append the Noise transport keys of each session to that file, so a capture can be decrypted offline. Release builds do not contain this code, and the security reviewer checks that.
- When one side rejects input, its trace records the record type, the length and the codec error, never the plaintext.

## 9. Pitfalls reviewers look for

1. Treating one `InputStream.read` or one `read` call as one frame. TCP is a byte stream; only `readFully` and `read_exact` are allowed for frames.
2. Signed arithmetic in Kotlin: bytes, shorts and ints read from the wire are unsigned values.
3. `Int` overflow in offset or size calculations.
4. Header and payload written in two calls without `tcpNoDelay`, which causes 40 ms stalls.
5. A writer that drops a field because it equals a default, or writes `null` for an absent optional field.
6. `deny_unknown_fields` on Rust wire types, which breaks forward compatibility.
7. UTF-16 lengths in Kotlin used where the protocol counts UTF-8 bytes.
8. Wall-clock time used for timeouts. Use `TimeSource.Monotonic` or `System.nanoTime()` in Kotlin and `Instant` in Rust. Retention time is the exception: it must stop during sleep, so it uses the `UptimeClock` of D-35, never `Instant`.
9. Blocking I/O on the Android main thread, or blocking file and hashing work inside a tokio task without `spawn_blocking`.
10. Closing a socket with unread received data, which sends a reset and can destroy the last message. Read to the end first on graceful closes.
11. On Windows, treating `ConnectionReset` on a UDP socket as fatal.
12. A Rust enum with struct variants that has `rename_all` but not `rename_all_fields`: the fields inside its variants stay snake_case on the wire. The control message vectors catch it.
13. A timeout that restarts on every read call, such as a bare `soTimeout` or one `timeout` per `read_exact`. A peer that sends one byte just before each timeout keeps the connection alive forever. Silence means that no complete frame has arrived (PROTOCOL.md 4.2, section 8).
14. Continuing, or retrying, a Noise handshake on the same connection after a failed message, and reading or decrypting a handshake message before its length has been checked (PROTOCOL.md 4.2).
15. Hashing or file I/O on the thread or task that decrypts or encrypts (D-64). On the API 19 emulator one stream would drop from about 5.4 to about 3.6 MiB/s.
16. Ending a session as silent or stalled because the own inbound queue is full, or watching only the queue while it is full, so that a revoked peer or a missed deadline is noticed late (PROTOCOL.md section 5, "Blocked delivery").
17. Closing the socket of a stranger without a reset, or with one only when the 5 seconds have passed. A peer can end its direction without having read anything, and the operating system then keeps the unsent data for minutes, in `LAST-ACK` as well as in `FIN-WAIT-1` (PROTOCOL.md section 5 rule 8). Closing before the wait has ended cuts the last records of an honest peer. Setting the zero linger early does not: it takes effect at the close (measured on Linux and Windows, D-90).
18. Dropping an established session because the hand-over queue is full, or giving back its place as a pending handshake before the queue has it (PROTOCOL.md 4.6).
19. Giving back the place of a stranger's session when the reader ends. The filled queue and the record in the hands of the consumer are then counted nowhere, and a stranger can repeat this under new keys while the storage hangs (PROTOCOL.md section 5, "Closing a session", rule 6).
20. Taking a zero linger for a reset in every case. On Windows a close with zero linger after `shutdown(SD_SEND)` is an ordinary one, and the system keeps the unsent data, for more than 600 seconds when the peer reads nothing (measured on Windows Server 2025 and on Windows 11 for ARM, D-90). On Linux it is a linger of more than zero that does not reset after `shutdown(SHUT_WR)`: when its time has passed, the data stays with the system (measured, D-90).
21. Taking `BytesOut` of the Windows `TCP_INFO_v0` for the number of different bytes sent. It counts repeated bytes and window probes, so after enough repeats it reaches the written number while data still waits. Take `BytesRetrans` off first, and ask for `BytesInFlight` 0 as well (measured, D-90).

## 10. Spikes that settle this early

- WP-0.S1: Kotlin Noise on BouncyCastle against `snow` over TCP, on the JVM and the API 19 emulator, with the fixed-key handshake vectors.
- WP-0.S2: the discovery sockets in section 4 on Linux, Windows and the Android emulators.
- WP-0.S3: the `FramedConnection` design of both languages under load, including blocking `java.net` with coroutines on API 19. If it cannot reach the throughput target, the architect records the alternative in a superseding decision. Result (2026-12-15, D-64, `docs/research/spike-S3-throughput.md`): the design holds, so no superseding decision is needed. The sockets are not the limit; Bouncy Castle ChaCha20-Poly1305 is, at about 5 MiB/s per stream on the API 19 emulator. Blocking `java.net` with coroutines costs about 17 percent CPU over the bare cipher there.
