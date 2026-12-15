# WP-0.S3a: Spike S3, Rust throughput peer and Rust-to-Rust measurements

- Owner agent: wdt-rust-engineer
- Lane: B desktop
- Path scope: `spikes/S3/desktop/` (its own Cargo project, not a member of the `desktop/` workspace)
- Tags: performance
- Depends on: WP-0.S1a (Noise peer, committed d187fa7)
- Split of WP-0.S3: S3a Rust peer and Rust-to-Rust numbers (this brief); S3b Kotlin on the JVM and on the API 19 and 37 emulators against this peer (lane A, after this WP).

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit.

## Goal

A Rust binary `s3-peer` that speaks the spike S3 wire contract below as sender or receiver, and a table of Rust-to-Rust throughput, CPU use and flush cost on localhost for chunk sizes 1, 4 and 8 MiB and 1, 2 and 4 streams. WP-0.S3b uses the same peer from Kotlin.

## Spike S3 wire contract (identical in WP-0.S3a and WP-0.S3b)

- Each stream is one TCP connection with its own Noise session. Handshake as in spike S1 (`Noise_XX_25519_ChaChaPoly_SHA256`, fresh static keys, empty payloads), but with the prologue `WDT-spike-S3`. Every Noise message carries a 2-byte big-endian length prefix, so a message is at most 65535 bytes, which allows 65519 bytes of plaintext.
- After the handshake, the sender's first transport message on every stream is a 24-byte session header: total size in bytes (u64 BE), chunk size in bytes (u32 BE), stream count (u16 BE), stream index (u16 BE), acknowledgement batch size in chunks (u32 BE, 1 means per chunk), and flush mode (u32 BE: 0 none, 1 per chunk, 2 per batch).
- The payload is deterministic: byte `i` of the file is `(i * 31 + 7) mod 251`, so both languages generate and check it without a fixture.
- Chunk `k` (0-based) covers bytes `[k * chunkSize, min((k + 1) * chunkSize, total))` and travels on stream `k mod streamCount`. Within its stream, a chunk is one 12-byte chunk header (chunk index u64 BE, chunk length u32 BE) as its own transport message, followed by the chunk bytes in transport messages of up to 65519 bytes.
- The receiver writes each chunk at its offset in one output file. Opening: create or truncate. With flush mode 1 it calls `sync_data` (Kotlin: `FileChannel.force(false)`) after every chunk; with flush mode 2 after every `batch` chunks on that stream and at the end.
- After each chunk (batch 1) or each `batch` chunks on a stream, and after the stream's last chunk, the receiver sends an acknowledgement transport message: the highest fully written and flushed chunk index on that stream (u64 BE). The sender may have at most 2 unacknowledged batches in flight per stream.
- When all streams have finished, the receiver computes BLAKE3 over the output file and sends it (32 bytes) on stream 0. The sender compares it with BLAKE3 over the generated payload and exits non-zero on mismatch.
- Command line:
  - `s3-peer receive --listen <address:port> --output <file>` accepts as many connections as the first session header announces, then exits.
  - `s3-peer send --connect <address:port> --total-mebibytes <n> --chunk-mebibytes <1|4|8> --streams <1|2|4> --batch <chunks> --flush <none|chunk|batch>`
- Both sides print one JSON line at the end, with the fields `role`, `totalBytes`, `chunkBytes`, `streams`, `batch`, `flush`, `wallMilliseconds`, `mebibytesPerSecond`, `userCpuMilliseconds`, `systemCpuMilliseconds` and `flushMilliseconds` (sum of time spent in sync calls, receiver only), then `ok`.

## Scope

1. `spikes/S3/desktop/`: Cargo project with `s3-peer`. Use tokio or std threads, whichever matches the `FramedConnection` design in `docs/architecture/CROSS_LANGUAGE_NETWORKING.md` sections 3 to 5 most closely, and say which. Use `snow` and `blake3` at the VERSION_BASELINE.md versions. You may copy the S1a framing code from `spikes/S1/desktop/`.
2. A measurement script in `spikes/S3/desktop/scripts/` that runs the matrix on localhost with a 1 GiB transfer: chunk 1, 4 and 8 MiB, times streams 1, 2 and 4, times flush `chunk` and `batch` (batch 8), plus a `none` row per chunk size for reference. The output file goes to a real disk path, not tmpfs, and the script says which file system that is. Each cell runs 3 times; the median is reported.
3. `spikes/S3/desktop/README.md` with the commands, the result table and the host description (CPU, disk, file system, kernel).
4. Tests: one Rust-to-Rust localhost run of the contract with a small transfer (8 MiB, chunk 1 MiB, 2 streams, both flush modes), plus unit tests for header encoding and the payload function.

## Out of scope

Kotlin (WP-0.S3b), fault injection and resume (WP-0.7 and Phase 1), and changes to `desktop/`.

## Inputs to read

- `docs/architecture/CROSS_LANGUAGE_NETWORKING.md` sections 3, 4, 5 and 9.
- `docs/architecture/DECISIONS.md` D-07 and D-26 only.
- `docs/testing/TRANSFER_RELIABILITY.md`, the experiment table rows E1, E2, E3 and E6 only.
- `spikes/S1/desktop/README.md` and its framing code.
- `CLAUDE.md` code rules: no comments, full names, builder style for structs with three or more fields.

## Acceptance criteria

1. The localhost contract test passes, and `cargo clippy --all-targets -- -D warnings` and `cargo fmt --check` are clean in `spikes/S3/desktop/`.
2. The README holds the full matrix (median of 3), with throughput, CPU and flush time.
3. The README gives a recommendation for chunk size, stream count and flush policy on desktop, and says whether D-07 and D-26 need a change. The architect decides; you only recommend.

## Notes from the orchestrator

- Token budget rules (`docs/plan/STATUS.md`): run the matrix once. Report in under 60 lines: CHANGED PATHS (`git add -N` new files, no `??`), COMMANDS RUN with results, the result TABLE, the RECOMMENDATION, and the exact `s3-peer` commands that WP-0.S3b will use.
- Stop every process you start by its process id. Delete the 1 GiB output files when done.

## Outcome (filled by the orchestrator after the commit)
