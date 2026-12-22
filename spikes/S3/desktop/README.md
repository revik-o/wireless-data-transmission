# Spike S3, Rust half (WP-0.S3a)

Rust throughput peer `s3-peer` and Rust-to-Rust numbers on localhost. Its own Cargo project, not a member of the `desktop/` workspace. Throw-away code. WP-0.S3b drives the same binary from Kotlin.

## Commands

| Purpose | Command |
|---|---|
| Build | `cargo build --release` |
| Tests | `cargo test --release` |
| Lint and format | `cargo clippy --all-targets -- -D warnings` and `cargo fmt --check` |
| Receiver | `target/release/s3-peer receive --listen 127.0.0.1:4803 --output <file>` |
| Sender | `target/release/s3-peer send --connect 127.0.0.1:4803 --total-mebibytes 1024 --chunk-mebibytes 4 --streams 2 --batch 8 --flush batch` |
| Sender without resume | the sender command plus `--disable-resume` |
| Traces | `--trace <file>` and `--transfer-identifier <text>` on `send` and `receive` |
| Matrix | `python3 -I scripts/run_matrix.py --peer $PWD/target/release/s3-peer --output-directory $PWD/target/matrix-output --results <file.json> > table.md` |

`--flush` is `none`, `chunk` or `batch`. Both processes print one JSON line and then `ok` on standard output; the receiver also writes `listening <address:port>` to standard error (use port 0 and read it). Failures write `s3-peer failed: <reason>` to standard error and exit with code 1. Ports from 32768 to 60999 can collide with outgoing connections on Linux; use a lower port or port 0.

## Resume, reconnect and trace (WP-0.7a)

- Resume is on by default in the `s3-peer` binary; `send --disable-resume` turns it off and restores the original wire format. The library default is off (`SenderSettings::resumable`).
- Wire change: the sender sets bit `0x100` (resumable) in the flush-mode word of the 24-byte session header; the flush mode stays in the low byte, and any other bit is rejected. When the bit is set, the receiver answers every connection with one 8-byte big-endian resume position (a count of chunks of that stream, as transport message). The position must be a multiple of the batch size or equal to the stream's chunk count; the sender rejects anything else.
- Compatibility: a Rust sender in resume mode cannot talk to the Kotlin S3 receiver (`spikes/S3/android`) unless it passes `--disable-resume`. A Kotlin sender to the Rust receiver still works, because the receiver follows the header bit.
- Behavior: after a connection is lost, each stream reconnects with a backoff from 200 ms to 2 s for up to 120 s (`RESUME_WINDOW`) and continues at the receiver's acknowledged position. A failed first connect still fails at once. The receiver ignores first connections that die before a header and keeps accepting for up to `RESUME_WINDOW`.
- Trace: `--trace <file>` appends one JSON object per line with the fields of TRANSFER_RELIABILITY.md section 6 (`monotonicMilliseconds`, `epochMilliseconds`, `implementation` "rust", optional `transferIdentifier`, `event`, and event fields). Events written: `sessionOpened`, `handshakeCompleted`, `chunkSent`, `chunkAcknowledged`, `sessionClosed` (with `reason`), `reconnectScheduled`, `reconnectSucceeded`, `transferResumed`, and exactly one terminal `transferCompleted` or `transferFailed` (with `errorCode`: `connectionLost`, `storageFailure`, `peerNotReachable`, `digestMismatch`, `protocolViolation`) as the last line. No file names are written.
- Known gaps: (1) there is no acknowledgement of the final digest, so a cut right after the receiver sent it can leave the sender retrying until the resume window ends and failing with `peerNotReachable` while the receiver reports completed (test `a_cut_that_swallows_the_digest_leaves_the_sender_failing_after_the_receiver_completed` asserts this behavior). (2) With flush mode `none` the acknowledgements are not durable, and the resume position lives in the receiver's memory only, so a killed receiver or sender process cannot resume. (3) A half-open old connection and a new one for the same stream are not arbitrated.

## Design

- Blocking `std::net` sockets and one thread per stream, not tokio. This matches the Kotlin side (`java.net.Socket`, one blocking loop per connection), so the two peers compare like for like. A stream thread both writes and reads (acknowledgements): before the first chunk of a new batch it waits while two batches are unacknowledged (`AcknowledgementWindow`, unit-tested), so at most 2 batches are ever in flight per stream, and after the last chunk it reads the remaining acknowledgements. Every socket has a 60 second read and write timeout and a 5 second connect timeout. The receiver accepts the first connection without a deadline and the others within 60 seconds (in resume mode it keeps accepting reconnections, see above). The tokio `FramedConnection` of CROSS_LANGUAGE_NETWORKING.md sections 4 and 5 is a production design that is not measured here.
- Framing, handshake and secure channel code is copied from `spikes/S1/desktop/` (prologue `WDT-spike-S3`).
- The payload has a period of 251 bytes, so the sender fills a chunk by copying from a pre-built repeated period instead of computing every byte. The sender computes the expected BLAKE3 before connecting, outside the timed interval.
- The receiver writes with `write_all_at` (Unix `pwrite`) into one shared file and calls `sync_data` as the session header's flush mode says. Unix only; the Windows `seek_write` path is not part of the spike.
- CPU time is the process-wide user and system time from `/proc/self/stat`, in clock ticks of 10 ms. The conversion assumes `CLK_TCK` is 100 (true on this host, `getconf CLK_TCK`); the code does not read it. Linux only.

## Contract details for WP-0.S3b

- Timed interval (wall clock and CPU sample): the sender starts it before the first connect; the receiver starts it when the first connection is accepted. Both stop it when every stream has finished its last chunk and its last acknowledgement: the receiver after sending the last acknowledgement of the last stream to finish, the sender after receiving it. The final BLAKE3 pass over the output file and the digest message are outside the interval. `mebibytesPerSecond` is `totalBytes` in MiB over that wall time. The CPU figures are the process's user and system time over the same interval.
- `digestMilliseconds` (extra, optional for Kotlin): from the end of the interval to the digest being sent (receiver) or received and compared (sender). It is about 310 ms for 1 GiB on this host.
- `role` is `send` or `receive`; `flush` is `none`, `chunk` or `batch`; `flushMilliseconds` is the sum of all `sync_data` times over all streams (so with several streams it can exceed the wall time); the sender reports 0.
- The stream index comes from the session header, not from the order of connections. Streams that own no chunks still connect, handshake and send the header. After the last chunk of a stream, the receiver acknowledges even an incomplete batch.
- Transport messages inside a chunk are never empty; the receiver rejects an empty message.
- Receiver caps: chunk size 1 byte to 64 MiB, 1 to 64 streams, batch at least 1, flush mode 0 to 2, stream index below the stream count; every later stream must repeat the first stream's total size, chunk size, stream count, batch and flush mode.
- Flush mode `chunk` syncs after every chunk and acknowledges at batch boundaries; `batch` syncs at batch boundaries (and the end of the stream); `none` never syncs.

## Host

| Item | Value |
|---|---|
| CPU | AMD Ryzen 7 7735U with Radeon Graphics, 8 cores, 16 logical CPUs |
| Memory | 30 GiB |
| Disk | Micron 2400 NVMe (MTFDKBA1T0QFM), 954 GB, non-rotational |
| File system of the output file | ext4 on dm-crypt (`/dev/mapper/nvme0n1p4_crypt`), real disk, not tmpfs |
| Kernel | 6.12.121+deb13-amd64 |
| Rust | cargo 1.100.1, release profile |
| Network | loopback (`127.0.0.1`), sender and receiver on the same machine |
| Load | An ordinary desktop session was running; load average about 4.6 during the run |

`sync` runs before every repetition and the output file is deleted after it.

## Result

1 GiB transfer, median of 3 runs per cell, receiver figures unless noted. Flush `chunk`, `batch` and `none` all acknowledge every 8 chunks (the `Batch` column), so only the flush policy differs between those rows. The last 9 rows are an extra: flush per chunk with an acknowledgement per chunk. Timed interval as in the contract section (the digest pass is excluded). One run of the whole matrix, 2026-12-15, after fix round 1.

| Chunk MiB | Streams | Flush | Batch | MiB/s | Wall ms | Sender CPU ms (user+sys) | Receiver CPU ms (user+sys) | Flush ms (sum over streams) | Digest ms |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 1 | chunk | 8 | 294 | 3488 | 870+220 | 860+1040 | 1845 | 306 |
| 1 | 2 | chunk | 8 | 549 | 1865 | 840+150 | 850+1040 | 1996 | 306 |
| 1 | 4 | chunk | 8 | 759 | 1349 | 890+210 | 950+1410 | 3025 | 303 |
| 4 | 1 | chunk | 8 | 417 | 2457 | 820+160 | 720+1010 | 884 | 304 |
| 4 | 2 | chunk | 8 | 744 | 1376 | 860+190 | 770+1150 | 986 | 305 |
| 4 | 4 | chunk | 8 | 906 | 1131 | 1140+290 | 940+2060 | 1488 | 323 |
| 8 | 1 | chunk | 8 | 374 | 2737 | 930+190 | 780+1280 | 909 | 349 |
| 8 | 2 | chunk | 8 | 657 | 1558 | 970+300 | 840+1570 | 899 | 317 |
| 8 | 4 | chunk | 8 | 1019 | 1005 | 1260+310 | 960+2070 | 918 | 318 |
| 1 | 1 | batch | 8 | 457 | 2242 | 760+150 | 710+970 | 724 | 314 |
| 1 | 2 | batch | 8 | 577 | 1776 | 1050+230 | 1030+1720 | 1298 | 354 |
| 1 | 4 | batch | 8 | 827 | 1238 | 940+190 | 850+2800 | 1815 | 365 |
| 4 | 1 | batch | 8 | 523 | 1959 | 770+150 | 650+1040 | 465 | 319 |
| 4 | 2 | batch | 8 | 831 | 1232 | 830+220 | 720+1340 | 742 | 314 |
| 4 | 4 | batch | 8 | 923 | 1110 | 970+260 | 840+2700 | 1334 | 320 |
| 8 | 1 | batch | 8 | 528 | 1938 | 790+150 | 660+1070 | 404 | 313 |
| 8 | 2 | batch | 8 | 837 | 1223 | 840+190 | 690+1380 | 724 | 337 |
| 8 | 4 | batch | 8 | 822 | 1246 | 1080+300 | 960+3020 | 1404 | 358 |
| 1 | 1 | none | 8 | 595 | 1721 | 840+210 | 800+910 | 0 | 434 |
| 1 | 2 | none | 8 | 1212 | 845 | 820+210 | 760+930 | 0 | 340 |
| 1 | 4 | none | 8 | 875 | 1170 | 1090+240 | 970+2390 | 0 | 549 |
| 4 | 1 | none | 8 | 449 | 2281 | 1160+210 | 1020+1180 | 0 | 318 |
| 4 | 2 | none | 8 | 1249 | 820 | 830+210 | 740+910 | 0 | 310 |
| 4 | 4 | none | 8 | 1298 | 789 | 990+260 | 800+1970 | 0 | 310 |
| 8 | 1 | none | 8 | 693 | 1478 | 790+120 | 710+770 | 0 | 310 |
| 8 | 2 | none | 8 | 1222 | 838 | 820+210 | 710+940 | 0 | 308 |
| 8 | 4 | none | 8 | 1303 | 786 | 960+290 | 790+1980 | 0 | 309 |
| 1 | 1 | chunk | 1 | 298 | 3431 | 890+320 | 780+990 | 1847 | 304 |
| 1 | 2 | chunk | 1 | 569 | 1799 | 840+320 | 830+960 | 1996 | 306 |
| 1 | 4 | chunk | 1 | 775 | 1321 | 930+430 | 960+1340 | 2994 | 306 |
| 4 | 1 | chunk | 1 | 421 | 2430 | 800+160 | 700+990 | 890 | 304 |
| 4 | 2 | chunk | 1 | 757 | 1353 | 830+240 | 790+1140 | 953 | 310 |
| 4 | 4 | chunk | 1 | 884 | 1159 | 1140+390 | 940+1960 | 1436 | 378 |
| 8 | 1 | chunk | 1 | 379 | 2704 | 950+190 | 830+1250 | 816 | 321 |
| 8 | 2 | chunk | 1 | 786 | 1303 | 870+190 | 790+1160 | 811 | 305 |
| 8 | 4 | chunk | 1 | 1069 | 957 | 1110+300 | 940+1880 | 913 | 306 |

Spread of the three runs inside a cell is below 10 percent in most cells. Larger spreads: 1/1/chunk (201 to 296 MiB/s), 8/2/chunk (529, 657, 799), 8/1/chunk (322, 374, 393), 1/2/none (910, 1212, 1228), 4/2/none (920, 1249, 1253), 4/1/none (446, 449, 505), 1/2/batch (540, 577, 664). The host was not idle and the disk is encrypted, so differences under about 15 percent between neighboring cells are not conclusions.

## Reading

- Flush `none` is the ceiling without durability: 450 to 690 MiB/s on one stream, about 1220 to 1250 on two and 1300 on four (4 and 8 MiB). Four streams add at most about 7 percent over two there, at about 1.7 times the receiver CPU.
- One stream is limited by one thread doing ChaCha20-Poly1305 and copying. Two streams add 59 to 78 percent with flush at 4 and 8 MiB chunks (26 to 87 percent over all chunk sizes) (more in the noisy `none` cells).
- Durability costs about a third against `none` on two streams with 4 and 8 MiB chunks (batch 831 and 837 against 1249 and 1222 MiB/s), and 40 to 46 percent for per-chunk flush with an acknowledgement every 8 chunks (744 and 657, the latter noisy).
- Flush per batch against per chunk, both with an acknowledgement every 8 chunks: per batch is faster on one and two streams at 4 and 8 MiB (523 against 417, 831 against 744, 837 against 657) and spends 19 to 56 percent less time in sync calls. On four streams per chunk is as fast at 4 MiB (906 against 923) and faster at 8 MiB (1019 against 822, where per batch also spends more time in sync calls), so no policy wins across all cells; with four streams the bursts of a 64 MiB batch per stream seem to cost more than the saved syncs.
- The acknowledgement size makes no visible difference: flush per chunk with acknowledgement per chunk (extra rows) is within noise of the same flush with acknowledgement every 8 chunks.
- Four streams with durable flush give 906 to 1019 MiB/s (chunk) or 822 to 923 (batch) against 831 to 837 for two streams with batch flush; the gain is 0 to 20 percent for 1.7 to 1.9 times the receiver CPU (user plus system per GiB, batch rows: 3.5 to 4.0 s with four streams, 2.1 to 2.8 s with two).
- Chunk size matters little from 4 MiB up. 1 MiB is slower on one and two streams with flush (294 and 549 against 417 and 744 per chunk at 4 MiB).
- The final BLAKE3 pass costs about 310 ms per GiB (3.3 GiB/s) and is no longer in the throughput figures. Before this fix it sat inside the timed interval and flattened the ratios.
- Every cell is far above what Wi-Fi or Gigabit Ethernet delivers (about 30 to 115 MiB/s), so on desktop neither the disk nor the CPU limits a real transfer. Localhost cannot show the effect of stream count on a lossy link (E2) or of chunk size on re-sent data after a fault (E1).

## Recommendation for desktop (the architect decides)

- Chunk size: keep 8 MiB. 4 and 8 MiB are within noise of each other; 1 MiB is slower with flush and adds acknowledgements and journal commits.
- Streams: 2 data connections are enough on one machine (about 830 MiB/s durable). 4 gives 0 to 20 percent more for much more CPU. Keep D-07's "up to four", start with 2 and add streams only when a link shows spare capacity; Wi-Fi behavior is for E2.
- Flush: the desktop numbers do not separate per batch from per chunk. Per batch of 8 chunks is faster at 1 and 2 streams and uses fewer sync calls, per chunk is as good at 4 streams. Prefer one flush per acknowledgement batch, as PROTOCOL.md already allows, and decide the batch size from the Android flash results (E3, WP-0.S4 and S3b), where sync cost is higher; the batch should be defined by bytes, since 8 chunks of 8 MiB is 64 MiB per stream that a crash can lose and re-send.
- D-07: no change. D-26: no change.
