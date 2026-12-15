# Spike S3, Kotlin half (WP-0.S3b)

Kotlin sender and receiver for the spike S3 wire contract (`docs/plan/work-packages/WP-0.S3a.md`, details in `spikes/S3/desktop/README.md`), measured against the Rust `s3-peer` on the JVM and on the API 19 and API 37 emulators. Own Gradle project, not part of `android/`. Throw-away code. Every number here was measured on one workstation and two emulators (M) unless marked D (taken from a document). Emulator numbers are not phone numbers; the real-device runs are checkpoint H1.

## Layout and commands

| Part | Content |
|---|---|
| `transfer` (JVM library, also runs on Android minSdk 19) | `noise` (copy of the spike S1 Noise XX code, prologue `WDT-spike-S3`, BouncyCastle `bcprov-jdk15to18` 1.87 including `Blake3Digest`), `wire` (session header, chunk header, payload pattern, acknowledgement window), `connection` (`SecureConnection`: blocking `java.net` socket, one reader and one writer coroutine on `Dispatchers.IO`, `Channel(64)` in both directions, `tcpNoDelay`, 60 s `soTimeout`), `session` (`TransferSender`, `TransferReceiver`), `measure` (CPU from `/proc/self/stat`, run report in the Rust JSON fields, primitive and flush benchmarks) |
| `peer-cli` | `s3-kotlin-peer receive|send|benchmark`, same options and JSON line as `s3-peer` |
| `app` | Android test app; instrumented tests in `app/src/androidTest` |
| `scripts` | `run_jvm_matrix.py`, `run_emulator_matrix.py` (modes `install`, `matrix`, `micro`, `raw`), `format_tables.py` |
| `results` | Captured JSON lines per run (`jvm`, `api19`, `api37`) |

| Purpose | Command (in `spikes/S3/android/`) |
|---|---|
| Rust peer | `cd ../desktop && cargo build --release` |
| JVM unit tests (20) | `./gradlew test` |
| JVM interop, both directions, 8 MiB, chunk 1 MiB, 2 streams, flush `chunk` and `batch`, byte-for-byte output check (4) | `./gradlew crossLanguageTest` |
| Build apps and the Kotlin peer | `./gradlew assembleDebug assembleDebugAndroidTest :peer-cli:installDist` |
| JVM matrix | `python3 -I scripts/run_jvm_matrix.py --rust-peer ../desktop/target/release/s3-peer --kotlin-peer peer-cli/build/install/s3-kotlin-peer/bin/s3-kotlin-peer --work-directory build/work --results results/jvm/matrix.jsonl` |
| Emulator, one AVD at a time | `ANDROID_SERIAL=emulator-5554 python3 -I scripts/run_emulator_matrix.py install ...` then `matrix --total-mebibytes 128 --batch-mebibytes 16 --chunks 8 --streams 1,2,4` (API 37) or `matrix --total-mebibytes 32 --batch-mebibytes 8 --chunks 1,4,8 --streams 1,2` (API 19), then `micro` and `raw` (common options `--rust-peer`, `--work-directory`, `--results-directory`) |

Device to host uses `10.0.2.2` through the emulator NAT; on API 37 the script grants `ACCESS_LOCAL_NETWORK` (S2 finding). Host to device: the device listens, the script runs `adb forward tcp:4803 tcp:4804` and removes it afterwards (`adb reverse` goes the other way, device to host; it is used for the extra route below). The device receiver writes to `filesDir` (app storage) and deletes the file. `s3-peer` writes on this host's ext4 on dm-crypt NVMe, never tmpfs.

Results of the tests: 20 JVM unit tests and 4 Rust interop tests pass; `DeviceLoopbackTest` (Kotlin to Kotlin, 8 MiB, on the device) passes on API 19 and 37, which also shows that kotlinx.coroutines 1.11.0 and BouncyCastle `jdk15to18` run on API 19 (multidex on). Every emulator cell below ended with the digest check of the sender, so each transfer passed. The 8 MiB interop transfers (chunk 1 MiB, 2 streams, flush `chunk` and `batch`, both directions) are the first rows of `matrix.jsonl` on each API.

## Host and emulators

| Item | Value |
|---|---|
| Host | AMD Ryzen 7 7735U, 8 cores, 16 logical, 30 GiB, Micron NVMe, ext4 on dm-crypt, kernel 6.12.121+deb13-amd64, desktop session running (same machine as the S3a numbers) |
| JVM | OpenJDK 17.0.21 (Gradle toolchain 17), run as `s3-kotlin-peer`, localhost |
| Emulator | Android emulator 37.3.10.0 with KVM, headless, `-no-snapshot`. API 37: `system-images;android-37.0;google_apis_playstore;x86_64`, 6 cores. API 19: `system-images;android-19;default;x86`, 4 cores, Dalvik |
| CPU time | `/proc/self/stat` user and system ticks of the whole process, 10 ms per tick (`CLK_TCK` is 100: checked on API 37, assumed on API 19). On the JVM this includes the JIT and garbage collector threads |
| Storage | The emulator's userdata partition is an image file on the host's ext4 on dm-crypt NVMe, reached through virtio. Writes go to the host page cache; a sync in the guest costs about 1 ms per MiB written here. This is not eMMC, an SD card or phone flash (E3 stays open for H1) |
| Network | Device to host crosses the emulator's user-mode NAT (slirp). Host to device crosses `adb forward`. Both are shown without crypto in the raw TCP row below |

## Primitives, M

| Where | ChaCha20-Poly1305 encrypt MiB/s | decrypt MiB/s | BLAKE3 MiB/s | Encrypt then hash MiB/s (computed, not measured) |
|---|---|---|---|---|
| JVM (host) | 274.3 | 273.7 | 512.6 | 178.7 |
| API 37 emulator | 36.6 | 36.3 | 58.7 | 22.5 |
| API 37 after `cmd package compile -m speed -f` | 31.8 | 31.8 | 56.3 | 20.3 |
| API 19 emulator | 5.6 | 5.4 | 11.2 | 3.7 |

Messages of 65519 bytes through the Noise transport (median of three 2 s windows after a 1 s warm-up). The last column is computed as 1/(1/encrypt + 1/BLAKE3), the rate of one thread doing both in sequence; nothing measured both together. The captured files in `results/` come from the earlier code, where this field was named `encryptThenHashMebibytesPerSecond`; it was computed the same way. The current code prints it as `computedEncryptThenHashMebibytesPerSecond`. Rust on the host does BLAKE3 at about 3.3 GiB/s (S3a, D).

Raw TCP without crypto (128 MiB on API 37, 64 MiB on API 19): device to host through the NAT 18.9 MiB/s (API 37) and 36.9 (API 19); host to device through `adb forward` 719.6 and 401.6.

Flush cost on app storage (64 MiB written, one run each):

API 37:

| Write MiB | fdatasync (`force(false)`) | Syncs | Wall ms | Sync ms | MiB/s |
|---|---|---|---|---|---|
| 1 | never | 0 | 59 | 0 | 1085 |
| 1 | every write | 64 | 96 | 66 | 668 |
| 1 | every 8 writes | 8 | 102 | 71 | 628 |
| 8 | never | 0 | 68 | 0 | 934 |
| 8 | every write | 8 | 106 | 75 | 604 |

API 19:

| Write MiB | fdatasync (`force(false)`) | Syncs | Wall ms | Sync ms | MiB/s |
|---|---|---|---|---|---|
| 1 | never | 0 | 58 | 0 | 1099 |
| 1 | every write | 64 | 83 | 56 | 775 |
| 1 | every 8 writes | 8 | 74 | 44 | 871 |
| 8 | never | 0 | 46 | 0 | 1379 |
| 8 | every write | 8 | 88 | 56 | 730 |

## JVM, Kotlin to Rust on localhost (1 GiB, one run per cell), M

Kotlin sender, Rust receiver unless the direction says otherwise. Compare with the Rust to Rust table in `spikes/S3/desktop/README.md` (batch 8: 831 MiB/s at 4 MiB, 2 streams; 837 at 8 MiB).

| Direction | Chunk MiB | Streams | Flush | Batch | MiB/s | Wall ms | Sender CPU ms (user+sys) | Receiver CPU ms (user+sys) | Flush ms (receiver) |
|---|---|---|---|---|---|---|---|---|---|
| kotlin-to-rust | 4 | 1 | batch | 8 | 226 | 4524 | 5100+470 | 680+1050 | 577 |
| kotlin-to-rust | 4 | 2 | batch | 8 | 385 | 2662 | 6020+750 | 770+1550 | 942 |
| kotlin-to-rust | 4 | 4 | batch | 8 | 479 | 2137 | 9220+1530 | 1180+3130 | 2308 |
| kotlin-to-rust | 8 | 1 | batch | 8 | 222 | 4617 | 5060+430 | 740+970 | 478 |
| kotlin-to-rust | 8 | 2 | batch | 8 | 395 | 2591 | 5380+680 | 810+1180 | 788 |
| kotlin-to-rust | 8 | 4 | batch | 8 | 446 | 2298 | 9130+1270 | 1280+3420 | 2102 |
| kotlin-to-rust | 4 | 2 | none | 8 | 436 | 2349 | 5370+640 | 720+930 | 0 |
| kotlin-to-rust | 8 | 2 | none | 8 | 429 | 2387 | 5950+550 | 800+840 | 0 |
| rust-to-kotlin | 8 | 2 | batch | 8 | 340 | 3012 | 1020+230 | 7710+2030 | 751 |
| rust-to-kotlin | 4 | 2 | batch | 8 | 348 | 2946 | 970+230 | 6900+2150 | 1097 |

## API 37 emulator (x86_64, 128 MiB per measurement cell, 8 MiB per interop cell), M

Batch is 16 MiB in chunks (2 chunks of 8 MiB). Device to host crosses the NAT, which carries only 18.9 MiB/s raw: those rows measure the NAT, not the Kotlin sender. The extra table sends through `adb reverse` instead (loopback on the device, no NAT).

| Direction | Route | Total MiB | Chunk MiB | Streams | Flush | Batch | Device MiB/s | Host MiB/s | Device CPU ms (user+sys) | Receiver flush ms |
|---|---|---|---|---|---|---|---|---|---|---|
| device-to-host | nat | 8 | 1 | 2 | chunk | 4 | 3.6 | 3.6 | 1910+20 | 50 |
| device-to-host | nat | 8 | 1 | 2 | batch | 4 | 4.1 | 4.2 | 1720+50 | 58 |
| device-to-host | nat | 128 | 8 | 1 | chunk | 2 | 9.1 | 9.1 | 11980+510 | 208 |
| device-to-host | nat | 128 | 8 | 1 | batch | 2 | 12.9 | 13.0 | 8250+310 | 108 |
| device-to-host | nat | 128 | 8 | 2 | chunk | 2 | 17.4 | 17.4 | 6580+310 | 190 |
| device-to-host | nat | 128 | 8 | 2 | batch | 2 | 16.4 | 16.4 | 6410+290 | 119 |
| device-to-host | nat | 128 | 8 | 4 | chunk | 2 | 16.5 | 16.5 | 6700+270 | 161 |
| device-to-host | nat | 128 | 8 | 4 | batch | 2 | 16.5 | 16.5 | 6780+330 | 98 |
| host-to-device | nat | 8 | 1 | 2 | chunk | 4 | 28.1 | 27.6 | 570+30 | 18 |
| host-to-device | nat | 8 | 1 | 2 | batch | 4 | 28.0 | 27.6 | 580+20 | 12 |
| host-to-device | nat | 128 | 8 | 1 | chunk | 2 | 32.9 | 32.9 | 4190+280 | 165 |
| host-to-device | nat | 128 | 8 | 1 | batch | 2 | 33.5 | 33.5 | 4060+330 | 147 |
| host-to-device | nat | 128 | 8 | 2 | chunk | 2 | 62.5 | 62.4 | 4230+310 | 213 |
| host-to-device | nat | 128 | 8 | 2 | batch | 2 | 61.9 | 61.8 | 4230+340 | 179 |
| host-to-device | nat | 128 | 8 | 4 | chunk | 2 | 105.1 | 104.7 | 4590+300 | 279 |
| host-to-device | nat | 128 | 8 | 4 | batch | 2 | 104.4 | 104.1 | 4680+300 | 422 |

Device to host through `adb reverse` (extra, same cells, one run). The 2-stream cells (19 and 27 MiB/s) are slower than the 1-stream cells (31 and 32); this is unexplained, probably noise or adb relay behavior, and was not repeated:

| Direction | Route | Total MiB | Chunk MiB | Streams | Flush | Batch | Device MiB/s | Host MiB/s | Device CPU ms (user+sys) | Receiver flush ms |
|---|---|---|---|---|---|---|---|---|---|---|
| device-to-host | adb-reverse | 128 | 8 | 1 | chunk | 2 | 31.3 | 31.3 | 4420+210 | 248 |
| device-to-host | adb-reverse | 128 | 8 | 1 | batch | 2 | 32.2 | 32.2 | 4250+260 | 83 |
| device-to-host | adb-reverse | 128 | 8 | 2 | chunk | 2 | 19.2 | 19.2 | 9110+1730 | 276 |
| device-to-host | adb-reverse | 128 | 8 | 2 | batch | 2 | 27.2 | 27.3 | 8060+890 | 117 |
| device-to-host | adb-reverse | 128 | 8 | 4 | chunk | 2 | 52.4 | 52.6 | 8310+600 | 184 |
| device-to-host | adb-reverse | 128 | 8 | 4 | batch | 2 | 64.0 | 64.2 | 7240+440 | 92 |

## API 19 emulator (x86, 32 MiB per measurement cell, 8 MiB per interop cell), M

Batch is 8 MiB in chunks (8, 2 and 1 chunks for chunk size 1, 4 and 8 MiB; at 8 MiB `batch` and `chunk` are the same policy). 32 MiB is the most that keeps the matrix under 5 minutes at 5 MiB/s per stream.

| Direction | Route | Total MiB | Chunk MiB | Streams | Flush | Batch | Device MiB/s | Host MiB/s | Device CPU ms (user+sys) | Receiver flush ms |
|---|---|---|---|---|---|---|---|---|---|---|
| device-to-host | nat | 8 | 1 | 2 | chunk | 4 | 5.9 | 5.9 | 2140+420 | 30 |
| device-to-host | nat | 8 | 1 | 2 | batch | 4 | 5.6 | 5.6 | 2210+400 | 37 |
| device-to-host | nat | 32 | 1 | 1 | chunk | 8 | 3.9 | 3.9 | 8160+1030 | 263 |
| device-to-host | nat | 32 | 1 | 1 | batch | 8 | 4.2 | 4.2 | 7640+1150 | 37 |
| device-to-host | nat | 32 | 1 | 2 | chunk | 8 | 9.3 | 9.3 | 6760+500 | 168 |
| device-to-host | nat | 32 | 1 | 2 | batch | 8 | 8.3 | 8.3 | 5930+1340 | 32 |
| device-to-host | nat | 32 | 4 | 1 | chunk | 2 | 5.6 | 5.6 | 6390+290 | 54 |
| device-to-host | nat | 32 | 4 | 1 | batch | 2 | 5.5 | 5.5 | 5870+290 | 35 |
| device-to-host | nat | 32 | 4 | 2 | chunk | 2 | 8.6 | 8.6 | 5730+1300 | 50 |
| device-to-host | nat | 32 | 4 | 2 | batch | 2 | 8.6 | 8.6 | 5710+1310 | 33 |
| device-to-host | nat | 32 | 8 | 1 | chunk | 1 | 5.6 | 5.6 | 5770+270 | 30 |
| device-to-host | nat | 32 | 8 | 1 | batch | 1 | 4.9 | 4.9 | 5660+1100 | 43 |
| device-to-host | nat | 32 | 8 | 2 | chunk | 1 | 10.2 | 10.2 | 6180+440 | 30 |
| device-to-host | nat | 32 | 8 | 2 | batch | 1 | 8.4 | 8.4 | 5870+1320 | 37 |
| host-to-device | nat | 8 | 1 | 2 | chunk | 4 | 6.4 | 6.4 | 2400+50 | 15 |
| host-to-device | nat | 8 | 1 | 2 | batch | 4 | 6.6 | 6.6 | 2330+40 | 5 |
| host-to-device | nat | 32 | 1 | 1 | chunk | 8 | 4.9 | 4.9 | 6780+180 | 56 |
| host-to-device | nat | 32 | 1 | 1 | batch | 8 | 4.8 | 4.8 | 6760+200 | 15 |
| host-to-device | nat | 32 | 1 | 2 | chunk | 8 | 8.0 | 8.0 | 7830+160 | 48 |
| host-to-device | nat | 32 | 1 | 2 | batch | 8 | 8.0 | 8.0 | 7800+230 | 15 |
| host-to-device | nat | 32 | 4 | 1 | chunk | 2 | 4.9 | 4.9 | 6660+190 | 23 |
| host-to-device | nat | 32 | 4 | 1 | batch | 2 | 4.9 | 4.9 | 6710+120 | 17 |
| host-to-device | nat | 32 | 4 | 2 | chunk | 2 | 8.2 | 8.2 | 7830+140 | 23 |
| host-to-device | nat | 32 | 4 | 2 | batch | 2 | 8.1 | 8.1 | 7760+210 | 16 |
| host-to-device | nat | 32 | 8 | 1 | chunk | 1 | 4.9 | 4.9 | 6720+160 | 17 |
| host-to-device | nat | 32 | 8 | 1 | batch | 1 | 4.9 | 4.9 | 6660+190 | 17 |
| host-to-device | nat | 32 | 8 | 2 | chunk | 1 | 8.2 | 8.2 | 7740+210 | 21 |
| host-to-device | nat | 32 | 8 | 2 | batch | 1 | 8.1 | 8.1 | 7800+160 | 17 |

## Reading

- The Kotlin implementation is bound by ChaCha20-Poly1305 in BouncyCastle on every platform, not by sockets, coroutines, flush or chunk size. Per stream the transfer runs at about the measured decrypt or encrypt rate: 5 MiB/s on API 19 (cipher 5.4 to 5.6), 33 on API 37 (cipher 36), 220 to 226 on the JVM (cipher 274). CPU per MiB gives the overhead of the coroutine design: API 19 host to device, one stream, 7.0 s CPU for 32 MiB is 217 ms/MiB against 185 ms/MiB for the cipher alone (about 17 percent more); API 37 35 ms/MiB against 28 (about 25 percent); JVM sender 5.6 s per GiB against 3.6 s (about 50 percent, including pattern fill and copies).
- Streams scale with the cores: API 19 4 to 5.6 MiB/s with one stream and 8 to 10 with two; API 37 host to device 33, 62 and 105 MiB/s with 1, 2 and 4 streams; JVM 222 to 226, 385 to 395 and 446 to 479.
- Chunk size 1, 4 and 8 MiB shows no effect beyond noise (API 19 host to device 4.8 to 4.9 MiB/s with one stream in all three sizes; JVM 4 against 8 MiB within 7 percent). The slower 1 MiB cells of device to host on API 19 (3.9 and 4.2 MiB/s against 5.5) are the only difference and come with the NAT jitter of that direction.
- Flush `chunk` against `batch`: no visible difference end to end on either emulator, because a sync costs about 1 ms per MiB here (API 37 host to device 128 MiB: 150 to 420 ms of sync time in a run of 1.2 to 4 s). The Rust receiver shows the same: batch spends less time in sync calls (108 against 208 ms at 8 MiB, one stream) without a throughput difference that survives the noise.
- Rust to Kotlin on the JVM (340 to 348 MiB/s at 2 streams) is held back by the Kotlin receiver (decrypt plus copy, 7.7 s user CPU per GiB); Kotlin to Rust (385 to 395) by the Kotlin sender. Neither limit matters on a LAN (Wi-Fi about 30 to 115 MiB/s, D from the S3a README).
- API 19 and hashing (E6), from the data: BLAKE3 costs about 90 ms/MiB (11.2 MiB/s) against about 185 ms/MiB for decryption (5.4 MiB/s), about half the cipher cost. In this design decryption runs in `SecureConnection.readLoop` and the copy and file write run in `TransferReceiver.receiveStream` on another IO thread, so hashing in the stream coroutine already runs beside decryption; it must not run on the cipher (reader) thread, where one stream would drop from about 5.4 to about 3.6 MiB/s (computed). A separate hash thread helps only when a core is free; with as many streams as cores it gains nothing, because the hash then competes with the ciphers. Chunks arrive out of order across streams, so a whole-file BLAKE3 needs the chunks reordered before hashing or a tree combination of per-chunk hashes; Bouncy Castle `Blake3Digest` does not expose tree combining, so that needs either buffering and reordering or an own implementation of the combine step. The present receiver hashes the whole file after the transfer (2.9 s for 32 MiB on API 19, outside the timed interval); for 1 GiB that would be about 90 s at this speed.
- Device sender via the NAT: 3.6 to 17 MiB/s on API 37 and 4 to 10 on API 19. API 37 saturates at the NAT limit (raw 18.9 MiB/s); API 19 stays below its raw 36.9 and is cipher bound.

## Recommendation for the architect (it decides)

- Chunk size: keep 8 MiB (D-07). Nothing here favors 1 or 4 MiB in speed. The cost of a large chunk is memory (one chunk buffer per stream plus the 64-message queues, about 2 x 4 MiB per stream) and re-sent data after a fault (E1, not measurable on an emulator).
- Starting stream count: 2. The second stream gives 1.6 to 1.9 times the throughput wherever the CPU is the limit, which is every Kotlin case here; four streams give 1.25 to 1.7 times over two when cores are free (API 37 host to device 62 to 105, JVM 385 to 479). Keep "up to four" and add streams only while the link is not full and the CPU is not (on API 19 the cipher uses a whole core per stream, so more streams than cores do nothing).
- Flush policy: one flush per acknowledgement batch, defined in bytes: 16 MiB per stream (2 chunks of 8 MiB). The emulator cannot separate it from per chunk, so this follows the desktop result (fewer syncs, no loss) and the crash-loss argument (at most two batches, 32 MiB per stream, are re-sent). Whether 16 MiB is right on eMMC or an SD card is E3 and needs H1.
- Blocking `java.net` on coroutines on API 19: good enough. It runs on API 19 with kotlinx.coroutines 1.11.0, costs about 17 percent CPU over the bare cipher, and the sockets are not the limit (raw TCP 400 MiB/s host to device). The limit is the cipher: 5 to 6 MiB/s per core on the API 19 emulator. If H1 shows the same on a real KitKat phone, one stream cannot fill Wi-Fi (30 MiB/s and up) and four streams reach 20 MiB/s on four cores at best; the architect must then decide how to treat old devices: accept the lower speed, or find a faster ChaCha20-Poly1305 in pure Kotlin (the rules allow only the BouncyCastle lightweight API on API 19 to 20, no JCE). I did not test a hand-tuned implementation.
- Hashing on API 19 (E6): keep it off the cipher thread (`readLoop`). Hashing after the write in the stream coroutine runs beside decryption; a separate thread only helps while a core is free. A whole-file digest needs reordering or tree combining first (see Reading). Decide on real KitKat hardware (H1).
- D-07 and D-26 need no change from this spike alone; the H1 run on real phones decides the API 19 stream count and whether the hash and the cipher budgets hold.

## Limits and notes

- Each cell ran once, not three times; neighbors within about 15 percent are not conclusions. The JVM matrix ran while the desktop session was active.
- Emulators run on x86 with KVM: Dalvik on API 19 and ART on API 37 on a Ryzen core. Phone CPUs (ARM, 2014 to 2026) differ; the absolute numbers say nothing about phones. After `cmd package compile -m speed -f` the cipher on API 37 did not get faster (31.8 against 36.6 MiB/s), so the slowness is not the JIT warm-up.
- The Kotlin side follows CROSS_LANGUAGE_NETWORKING.md section 4 for threads, queues and options, but without the frame-completion watchdog, the write-stall watchdog, keep-alive and the network binding; it uses a 60 s `soTimeout` like the Rust peer's 60 s timeouts.
- For WP-0.7: a failed handshake or session header decode leaks the socket (`SecureConnection.respond` and `openStream` do not close it on failure), and a blocking `ServerSocket.accept` is not cancellable by coroutine cancellation (only closing the server socket ends it).
- No defect found in the Rust peer. Two defects of my own code showed up in the tests and are fixed: a stream that owns no chunks closed its socket before the writer sent the session header (the sender now waits for its queue to drain before closing), and tests that blocked the single `runBlocking` thread.
