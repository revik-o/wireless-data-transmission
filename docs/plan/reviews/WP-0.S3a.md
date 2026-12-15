# WP-0.S3a reviews

## Engineer report, round 0 (summary, 2026-12-15)

**Change.** `s3-peer` in `spikes/S3/desktop/`. It uses blocking `std::net` with one thread per stream, to match the Kotlin model. The S1 framing and Noise code is copied, with the prologue `WDT-spike-S3`. The code is Unix-only (`write_all_at`, `/proc`).

**Tests.** 26 unit tests and 7 integration tests. The output is checked byte for byte, and two-process runs are included. fmt and clippy are clean.

**Matrix.** 1 GiB, median of 3, on ext4 on LUKS over NVMe. The host was busy, so spreads reached 15 to 45 percent.
- Flush per chunk: 280 to 732 MiB/s.
- Flush per batch of 8: 237 to 712 MiB/s.
- No flush: 565 to 986 MiB/s.
- Flushing per batch was faster in 6 of 9 cells, with 7 to 50 percent less sync time.

**Recommendation** (the architect decides):
- keep 8 MiB chunks;
- start with 2 streams, up to 4;
- flush per acknowledgement batch; consider a batch measured in bytes, since 8 x 8 MiB is 64 MiB at risk per stream;
- D-07 and D-26 unchanged.

Localhost cannot answer E1 or E2 on lossy links.

## wdt-code-reviewer, round 1

Verdict: REQUEST_CHANGES

Blocking:
1. `sender.rs:110-116`: the window allows 3 unacknowledged batches, but the contract allows 2. Wait while `sent_batches - acknowledged_batches >= 2`, with a unit test.
2. `receiver.rs:241-245` and `sender.rs:61`: the final BLAKE3 pass counts in the wall time and CPU. Stop timing at the last acknowledgement, define the timed interval for S3b, and rerun.
3. `run_matrix.py:15`: the `chunk` rows run with batch 1 and the `batch` rows with batch 8, so the flush comparison is confounded. Run the `chunk` rows at batch 8.

Non-blocking:
- State the assumed `CLK_TCK`.
- Write the "no empty transport message" rule and the receiver caps into the contract text.
- Make test output cleanup survive failures.

Confirmed:
- header layouts, payload formula, mapping, acknowledgement value, digest on stream 0, prologue, segment size, JSON fields, command line;
- versions;
- 33 tests pass;
- clippy, fmt and the style gate are clean.

## Engineer report, fix round 1 (summary)

- **Window:** `acknowledgement_window.rs` enforces at most 2 batches in flight. It has 3 tests, one simulating 20 batches.
- **Timing:** `completion_mark.rs` stops the clock and the CPU sample at the last acknowledgement. The BLAKE3 pass runs afterwards and is reported as `digestMilliseconds`, about 310 ms per GiB. The README defines the timed interval for S3b.
- **Matrix:** rerun with every row at batch 8, plus extra rows that flush per chunk and acknowledge per chunk. Receiver medians in MiB/s, for 1, 2 and 4 streams:

  | Chunk | Flush per chunk | Flush per batch | No flush |
  |---|---|---|---|
  | 4 MiB | 417 / 744 / 906 | 523 / 831 / 923 | 449 / 1249 / 1298 |
  | 8 MiB | 374 / 657 / 1019 | 528 / 837 / 822 | 693 / 1222 / 1303 |

- **Recommendation:**
  - 8 MiB chunks;
  - 2 streams to start, up to 4;
  - flush per acknowledgement batch, with the batch size set in bytes after the Android flash results;
  - D-07 and D-26 unchanged.
- **Checks:** 30 unit and 7 integration tests pass; fmt and clippy are clean.

## wdt-code-reviewer, round 2 (confirmation)

Verdict: APPROVE

- All three blocking findings are fixed, with no new defects.
- The recommendation follows from the new table.
- 30 unit and 7 integration tests pass; clippy, fmt and the style gate are clean.

Non-blocking:
- The README's "60 to 80 percent" range was wrong. The orchestrator corrected the sentence to "59 to 78 percent at 4 and 8 MiB (26 to 87 percent over all sizes)".
- `digestMilliseconds` is optional for Kotlin; the WP-0.S3b brief says so.
