# WP-0.S3b: Spike S3, Kotlin throughput on the JVM and the API 19 and 37 emulators

- Owner agent: wdt-android-engineer
- Lane: A Android
- Path scope: `spikes/S3/android/` (its own Gradle project like `spikes/S2/android/`, not part of `android/`)
- Tags: performance
- Depends on: WP-0.S3a (Rust peer, committed 6649d09), WP-0.S1b (Kotlin Noise on Bouncy Castle, `spikes/S1/android/`)

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit.

## Goal

A Kotlin sender and receiver that speak the spike S3 wire contract against the Rust `s3-peer`. Measure:
- Kotlin (JVM) to Rust on localhost;
- the API 37 emulator to the host;
- the API 19 emulator to the host, with blocking `java.net` on coroutines (`Dispatchers.IO`, one reader and one writer per connection, as `docs/architecture/CROSS_LANGUAGE_NETWORKING.md` section 4 describes);
- the cost of flushing per chunk against per batch on the emulator's storage (E3), and hashing and encryption throughput on the API 19 emulator (E6).

## The contract

The contract is the "Spike S3 wire contract" in `docs/plan/work-packages/WP-0.S3a.md`. Also follow the section "Contract details for WP-0.S3b" in `spikes/S3/desktop/README.md`:
- the timed interval ends at the last acknowledgement, before the digest;
- the stream index comes from the session header;
- transport messages are never empty;
- the receiver caps;
- `digestMilliseconds` is optional for Kotlin; report it if you can.

The Rust peer is `spikes/S3/desktop/target/release/s3-peer` (build it with `cd spikes/S3/desktop && cargo build --release`). Its command lines are in that README.

## Scope

1. `spikes/S3/android/`, with:
   - a shared Kotlin module that runs on the JVM and on Android (minSdk 19);
   - a JVM command-line runner;
   - an Android test app.

   Reuse the Noise and framing code from `spikes/S1/android/` (copy it; prologue `WDT-spike-S3`). BLAKE3 from Bouncy Castle, at the version in VERSION_BASELINE.md. The CPU figure on Android comes from `/proc/self/stat`; on the JVM use `ThreadMXBean` or `/proc`, and say which.
2. Interop tests:
   - Kotlin sender to Rust receiver, and Rust sender to Kotlin receiver, on the JVM over localhost: 8 MiB, chunk 1 MiB, 2 streams, flush `chunk` and `batch`. The test checks the output byte for byte, or by the BLAKE3 digest message.
   - The same 8 MiB transfer from both emulators to the host. Use `10.0.2.2` for device to host. Use `adb reverse` for host to device if you test that direction.
3. Measurements, each cell run once (3 runs only where the cell is cheap), with a smaller total where 1 GiB is too slow or too big for the emulator. State the size.
   - JVM Kotlin to Rust: chunk 4 and 8 MiB × streams 1, 2 and 4 × flush `batch` (batch 8), plus the `none` row.
   - API 37 emulator to host (device sends) and host to device (device receives and writes to app storage): chunk 8 MiB, streams 1, 2 and 4, flush `chunk` and `batch`.
   - API 19 emulator, the same two directions: chunk 1, 4 and 8 MiB × streams 1 and 2 × flush `chunk` and `batch`. API 19 is the E1, E3 and E6 target.
   - A micro-benchmark on both emulators: ChaCha20-Poly1305 through the Noise transport, and BLAKE3, in MiB/s. Say whether hashing on API 19 is fast enough to stay inline, or must move to its own thread (E6).
4. `spikes/S3/android/README.md` with the commands, the tables, the host and emulator description (emulator storage is the host's disk through virtio, so say what that means for E3), and a recommendation, for the architect, on:
   - chunk size;
   - starting stream count;
   - flush policy and batch size in bytes;
   - whether blocking `java.net` on coroutines on API 19 is good enough.

## Out of scope

Real phones (checkpoint H1), Wi-Fi (E2), fault injection, and changes to `android/` or `spikes/S3/desktop/` (if the Rust peer has a defect, report it; do not fix it).

## Inputs to read

- `docs/plan/work-packages/WP-0.S3a.md`: the contract section.
- `spikes/S3/desktop/README.md`: the contract details and results sections.
- `spikes/S1/android/`: the Noise and framing code and the Gradle layout.
- `docs/architecture/CROSS_LANGUAGE_NETWORKING.md` sections 3 and 4.
- `docs/testing/TRANSFER_RELIABILITY.md`: the experiment rows E1, E3 and E6 only.
- `CLAUDE.md` code rules: no comments, full names, named lambda parameters (`_ ->` when the parameter is unused), builder style for three or more fields.

## Acceptance criteria

1. JVM interop tests pass in both directions, and emulator transfers pass on API 19 and API 37.
2. The README has the tables and the recommendation, with results marked M (measured) or D (documented). Emulator numbers are not phone numbers; say so.
3. The style gate is clean on `spikes/S3/android`.

## Notes from the orchestrator

- Lessons from WP-0.S2b review:
  - a background reader must never swallow an `IOException` while it is running: keep it and rethrow it;
  - name every lambda parameter, using `_ ->` when it is unused.
- Token budget rules: run each measurement once. Report in under 60 lines: CHANGED PATHS (`git add -N` new files, no `??`), COMMANDS RUN with results, the TABLES, the RECOMMENDATION.
- Stop every emulator, `s3-peer` and Gradle daemon you start, by its process id. Delete large output files on the host and in the emulators.

## Outcome (filled by the orchestrator after the commit)
