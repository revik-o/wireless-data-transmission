# Spike S3: transfer throughput

Work packages WP-0.S3a (Rust, `spikes/S3/desktop/`) and WP-0.S3b (Kotlin, `spikes/S3/android/`), December 2026. Reviews: `docs/plan/reviews/WP-0.S3a.md` and `docs/plan/reviews/WP-0.S3b.md`. Raw tables and the exact wire contract of the spike: the two READMEs. Decision: D-64 (amends D-07 and D-26). Written by `wdt-architect` on 2026-12-15 (FU-37).

## 1. Question

How fast is a parallel, chunked, Noise-encrypted transfer in each language, and what limits it? Which chunk size, stream count and flush policy should the protocol use? Does blocking `java.net` with coroutines hold up on API 19? Must hashing move to its own thread (E6)? How is a file digest computed when chunks arrive out of order across streams?

## 2. Answer

- The desktop is never the limit on a LAN. Rust to Rust on localhost reaches about 830 MiB/s durably on two streams.
- Kotlin is limited by Bouncy Castle ChaCha20-Poly1305 everywhere, not by sockets, coroutines, chunk size or flush. Per stream it runs at about the cipher rate: about 5 MiB/s on the API 19 emulator, 33 on API 37 and 220 on the JVM. Streams scale with free cores.
- Chunk size stays 8 MiB. The sender starts with 2 streams and grows to at most 4. The receiver flushes once per acknowledgement batch, and the batch is defined in bytes: 16 MiB per stream. Hashing and file I/O stay off the cipher thread. The entry digest is the hash list that PROTOCOL.md 7.2 already defines, so no whole-file hash and no reordering is needed. All of this is D-64.
- Open until checkpoint H1: the real speed of a KitKat phone (risk R1), flush cost on eMMC and SD cards (E3), and the stream count on real Wi-Fi (E2).

## 3. What each half measured

### 3.1 Rust to Rust (WP-0.S3a)

Host: Ryzen 7 7735U, NVMe with ext4 on dm-crypt, loopback. Blocking `std::net`, one thread per stream. Each run is 1 GiB, and each cell is the median of 3 runs. Figures are receiver MiB/s with an acknowledgement every 8 chunks. The final BLAKE3 pass is excluded; it costs about 310 ms per GiB.

| Chunk | Flush | 1 stream | 2 streams | 4 streams |
|---|---|---|---|---|
| 1 MiB | per chunk | 294 | 549 | 759 |
| 4 MiB | per chunk | 417 | 744 | 906 |
| 8 MiB | per chunk | 374 | 657 | 1019 |
| 1 MiB | per batch | 457 | 577 | 827 |
| 4 MiB | per batch | 523 | 831 | 923 |
| 8 MiB | per batch | 528 | 837 | 822 |
| 4 MiB | none | 449 | 1249 | 1298 |
| 8 MiB | none | 693 | 1222 | 1303 |

- Durability costs about a third against no flush on two streams.
- Flushing per batch beats flushing per chunk on 1 and 2 streams and uses 19 to 56 percent less sync time. On 4 streams no policy wins: with 64 MiB batches per stream, the bursts seem to cost more than the saved syncs.
- 4 streams add 0 to 20 percent over 2 for 1.7 to 1.9 times the receiver CPU: 3.5 to 4.0 s against 2.1 to 2.8 s per GiB in the batch rows.
- 4 MiB and 8 MiB are within noise of each other. 1 MiB is slower once flushing is on.

### 3.2 Kotlin (WP-0.S3b)

The Kotlin side is the same wire contract against the Rust peer. It uses blocking `java.net` with one reader and one writer coroutine per connection and `Channel(64)` queues, Bouncy Castle `bcprov-jdk15to18` 1.87 and kotlinx.coroutines 1.11.0. Each cell ran once.

Primitives, 65,519-byte messages, MiB/s:

| Where | Encrypt | Decrypt | BLAKE3 |
|---|---|---|---|
| JVM (host) | 274 | 274 | 513 |
| API 37 emulator, x86_64, ART | 36.6 | 36.3 | 58.7 |
| API 19 emulator, x86, Dalvik | 5.6 | 5.4 | 11.2 |

Transfers, MiB/s, 8 MiB chunks unless noted:

| Case | 1 stream | 2 streams | 4 streams |
|---|---|---|---|
| JVM, Kotlin to Rust, 1 GiB, per batch (4 MiB chunks / 8 MiB chunks) | 226 / 222 | 385 / 395 | 479 / 446 |
| JVM, Rust to Kotlin, 1 GiB, per batch (4 / 8 MiB chunks) | | 348 / 340 | |
| API 37, host to device (`adb forward`), 128 MiB, 16 MiB batch | 33 | 62 | 105 |
| API 37, device to host through the emulator NAT (raw TCP 18.9) | 9 to 13 | 16 to 17 | 16.5 |
| API 37, device to host through `adb reverse` | 31 to 32 | 19 to 27 (unexplained, not repeated) | 52 to 64 |
| API 19, host to device, 32 MiB, chunks of 1, 4 and 8 MiB | 4.8 to 4.9 | 8.0 to 8.2 | |
| API 19, device to host through the NAT (raw TCP 36.9) | 3.9 to 5.6 | 8.3 to 10.2 | |

The README's route column says `nat` for the host-to-device rows. The script reaches the device through `adb forward` for that direction.

- On every target, each stream runs at about the cipher rate. CPU overhead over the bare cipher is about 17 percent on API 19, 25 percent on API 37 and 50 percent for the JVM sender (pattern fill and copies included).
- Chunk size (1, 4 or 8 MiB) and flush policy make no visible difference on the emulators.
- On the emulators, a sync costs about 1 ms per MiB written, because the guest's storage is an image file in the host page cache.
- On API 19, BLAKE3 costs about 90 ms per MiB and decryption about 185. One thread doing both would fall from about 5.4 to about 3.6 MiB/s (computed, not measured).
- The spike receiver hashed the whole output file after the transfer, outside the timed interval: 2.9 s for 32 MiB on API 19, which would be about 90 s for 1 GiB.

## 4. What the spikes cannot tell

| Limit | Effect |
|---|---|
| Localhost (S3a and the JVM runs) | No loss, no latency, no Wi-Fi. Stream count on a lossy link (E2) and re-sent data after a fault (E1) are unmeasured |
| Emulator storage | Writes land in the host page cache, so flush cost on eMMC, SD cards or phone flash (E3) is unknown |
| Emulator network | Device to host crosses the user-mode NAT (18.9 MiB/s raw on API 37), and host to device crosses `adb forward`. Neither is Wi-Fi |
| Emulator CPU | x86 Dalvik and ART on a Ryzen core under KVM. A 2014 ARM phone core can be much slower or behave differently, so the API 19 figure is neither an upper nor a lower bound for a real KitKat phone |
| Windows | The Rust peer is Unix only (`pwrite`, `/proc`). `FlushFileBuffers` cost is not measured |
| Single runs, busy host | Kotlin cells ran once, and the host ran a desktop session. Differences under about 15 percent are not conclusions |
| Batch size | S3a used 64 MiB batches per stream and S3b 8 or 16 MiB. A 16 MiB batch was never run on desktop. With a 32 MiB window per stream it covers about 280 ms at 115 MiB/s, which is ample on a LAN (section 5) |
| No production structure | No frame watchdogs, keep-alive or network binding, no journal (SQLite commits are not in the flush figures), and no hashing during the transfer |

## 5. Answers and how D-64 uses them

| Question | Answer | D-64 point |
|---|---|---|
| Chunk size | 8 MiB stays. 4 and 8 are equal on every target, and 1 MiB is slower with flushing | 1 |
| Streams | Start with 2: the second stream gives 1.6 to 1.9 times wherever the CPU is the limit, and about 1.6 on desktop. Grow to at most 4 only while it pays: 1.25 to 1.7 times when cores are free, 0 to 20 percent on desktop at 1.7 to 1.9 times the CPU | 2 |
| Flush | One flush per acknowledgement batch, defined in bytes: 16 MiB, 32 chunks or 250 ms per stream, with a 32 MiB window per stream. A receiver crash loses at most 16 MiB per stream (64 MiB with four), and at most 32 MiB per stream is re-sent (128 MiB with four), down from 256 MiB per transfer | 3 |
| Hashing (E6, provisional) | Hash in the stream worker that also writes, never on the cipher thread. No separate hash thread: on API 19 the worker needs about half the cipher's time, so it keeps pace with one cipher thread | 4 |
| Out-of-order chunks | Each chunk is hashed on its own stream in segment order. The entry digest is BLAKE3 over the chunk digests in index order (PROTOCOL.md 7.2), so there is no reorder buffer and no tree combining, and Bouncy Castle `Blake3Digest` is enough. The wire format is unchanged | 5 |
| `java.net` on API 19 (D-26) | Good enough: it runs with kotlinx.coroutines 1.11.0, costs 17 percent CPU over the cipher, and raw TCP is far faster than the cipher. `java.nio` is not revisited | 6 |

## 6. API 19 risk (R1)

On the API 19 emulator, one stream carries about 5 MiB/s and two streams 8 to 10 MiB/s, limited by Bouncy Castle ChaCha20-Poly1305 on Dalvik. Hashing adds about half the cipher's CPU per MiB, which the stream worker absorbs only while a core is free. At these rates, 1 GiB takes about 2 to 3.5 minutes. A real 2014 phone may be slower. The Kotlin Noise is built on the Bouncy Castle lightweight API (D-06, D-42), and a platform ChaCha20-Poly1305 is considered only from API 28 (WP-8.1d). The Xperia M2's own Wi-Fi may also be the limit, and raw TCP on the same link shows which one is. MASTER_PLAN.md risk R1 already plans to accept device-limited speed and never block the UI. Whether that holds for whatever number H1 brings is an owner question filed from FU-37 in `docs/plan/DECISIONS_NEEDED.md`.

## 7. What checkpoint H1 must measure on the real KitKat phone

For each run, record the model, Android version, runtime (Dalvik or ART, from `java.vm.version`: 1.x is Dalvik, 2.x is ART), core count, Wi-Fi band and link rate. Use the product's benchmark build (`device-report`, `bench-link`); where those do not cover an item yet, use the spike's `micro` and `matrix` modes.

1. Primitives on the phone (E6): ChaCha20-Poly1305 encrypt and decrypt and BLAKE3 in MiB/s, single thread, after a warm-up.
2. Raw TCP over the home Wi-Fi in both directions with 1, 2 and 4 streams. This is the link ceiling, and the T4 budget uses it.
3. A 1 GiB file in both directions over Wi-Fi with the production pipeline (hashing during the transfer, flush per 16 MiB batch). Force 1, 2, 3 and 4 streams in a test build, then run once with the growth rule: MiB/s, CPU ms per MiB, and the stream count the rule settled on. The forced runs show whether the rule chose well.
4. Flush cost (E3) on internal storage, and on the SD card if the phone has one: `fdatasync` after 8, 16 and 32 MiB written, in ms and as end-to-end MiB/s. If one flush of 16 MiB takes longer than receiving 16 MiB at the measured rate, D-64 point 3 changes the batch size.
5. Sustained speed: the first and the last minute of a 2 GB transfer with the screen off (checklist step 1.13), to show thermal throttling.
6. Pass or fail against PERFORMANCE.md T4, and the T8 CPU per GiB.

Earlier and cheaper: the spike's `micro` mode needs no network. It measures items 1 and 4 (internal storage) over USB on any adb device, and the `matrix` mode with `--directions host-to-device`, or with `--route adb-reverse`, measures item 3 over USB instead of Wi-Fi. The owner question filed from FU-37 proposes running it on the Xperia M2 before H1.

## 8. What moves where

| Item | Where |
|---|---|
| E1: throughput half answered here; re-sent data after a fault | L2 lab (WP-0.7, WP-1.12); the API 19 device at H1 |
| E2: stream count and the growth rule constants on real links | L2 lab with netem (Q-37), H1 and H2 on real Wi-Fi |
| E3: flush per 16 MiB batch on eMMC and SD cards; on Windows SSDs | H1 (phones); WP-1.13 on the Windows runner and H2 (ThinkPad) |
| E6: provisional answer here | Confirmed on the Xperia M2 at H1, or earlier if the owner agrees |
| Engine memory on the legacy flavor | WP-1.1: four streams with `Channel(64)` queues of 64 KiB records hold up to 4 MiB per queue, against the 24 MiB budget of TRANSFER_RELIABILITY.md section 8 |
| WP-0.7 follow-ups from S3b | The socket leak after a failed handshake or session header, and the blocking `ServerSocket.accept` that coroutine cancellation does not end |
