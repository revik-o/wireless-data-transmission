# WP-0.S1a: Spike S1, Rust Noise reference peer and Rust crypto throughput

- Owner agent: wdt-rust-engineer
- Lane: B desktop
- Path scope: `spikes/S1/desktop/` (its own Cargo project, not a member of the `desktop/` workspace)
- Tags: security
- Depends on: WP-0.4a (Rust workspace, versions), committed
- Size estimate: S

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. The engineer does not commit. The orchestrator commits after the reviews.

## Goal

A small Rust binary `s1-peer` built on `snow` speaks the spike wire contract below as initiator or responder, so the Kotlin half (WP-0.S1b) can prove a cross-language handshake. Rust throughput numbers for ChaCha20-Poly1305 (through `snow` transport) and BLAKE3 on this host give the desktop baseline for the S1 report.

## Scope

- `spikes/S1/desktop/`: Cargo project with `s1-peer` (both roles per the contract) and a benchmark binary or test that measures, on this host, release build:
  - Noise transport encrypt plus decrypt throughput with 60000-byte messages (MiB/s);
  - BLAKE3 hashing throughput (`blake3` crate) on 64 MiB of data (MiB/s);
  - handshake time (median of 100).
- Use `snow` and `blake3` at the versions in `docs/research/VERSION_BASELINE.md` (snow 0.10.3, blake3 1.8.9) and tokio or std blocking sockets, whichever is simpler.
- Tests: a Rust-to-Rust run of the full contract over localhost (both roles), and the official Noise test vectors for `Noise_XX_25519_ChaChaPoly_SHA256` through `snow` (from the cacophony or snow vector files; record the source URL and license; if vectors cannot be vendored under a compatible license, download them in the test script and say so).
- A `README.md` in `spikes/S1/desktop/` with the exact commands.

## Spike S1 wire contract (identical in WP-0.S1a and WP-0.S1b)

- Protocol name `Noise_XX_25519_ChaChaPoly_SHA256`, prologue the ASCII bytes `WDT-spike-S1`, empty handshake payloads.
- Over TCP, every Noise message (handshake and transport) is framed with a 2-byte big-endian length prefix, so each message is at most 65535 bytes.
- Each run generates fresh static key pairs on both sides.
- Script after the handshake:
  1. The initiator sends the transport message `ping`; the responder answers `pong`.
  2. The initiator sends 1000 transport messages of 60000 random bytes each, followed by the message `done`.
  3. The responder answers with the SHA-256 of everything it received, as 32 raw bytes in one transport message.
  4. The initiator compares that with its own SHA-256 and exits non-zero on mismatch.
- Both sides print one line `handshake-hash <64 lowercase hex>` to standard output, then `ok` on success. A test compares the two hashes.
- Command line of the Rust peer `s1-peer` (WP-0.S1a): `s1-peer respond --listen <address:port>` and `s1-peer initiate --connect <address:port>`. A responder serves one connection and then exits.
- From an Android emulator, the host is `10.0.2.2`. Use `adb reverse tcp:<port> tcp:<port>` or `adb forward` when the emulator listens.

## Out of scope

- Production modules (`android/core/crypto`, `desktop/crates/*`): the spike informs WP-1.x and is not promoted here.
- `docs/` (propose text in the report; the orchestrator commits `docs/research/spike-S1-noise.md` from both reports).
- Code from GPL projects; clean-room only.

## Inputs to read

- `docs/architecture/DECISIONS.md` (Noise and crypto decisions, D-42), `docs/protocol/PROTOCOL.md` (handshake section), `docs/architecture/CROSS_LANGUAGE_NETWORKING.md`
- `docs/research/VERSION_BASELINE.md`
- `spikes/README.md` (spike code is excluded from the style gate, but write it cleanly: full names, no comments)

## Acceptance criteria

1. `cargo test --release` in `spikes/S1/desktop/` passes the vectors and the Rust-to-Rust contract run in both directions.
2. `s1-peer respond` and `s1-peer initiate` interoperate and print matching `handshake-hash` lines.
3. Throughput and handshake numbers on this host (CPU model from `/proc/cpuinfo`), each the median of at least 5 runs.

## Required tests

- Vectors and the Rust-to-Rust contract test. Reliability: none.

## Commands to run

- `cd spikes/S1/desktop && cargo build --release && cargo test --release && cargo clippy --all-targets -- -D warnings`
- the benchmark command

## Notes from the orchestrator

- The Kotlin half (WP-0.S1b) runs in parallel against this contract and will call `spikes/S1/desktop/target/release/s1-peer`. Keep the command line exactly as written.
- Report: SUMMARY, CHANGED PATHS, COMMANDS RUN with results, NUMBERS (table), NEW DEPENDENCIES, PROPOSED TEXT for `docs/research/spike-S1-noise.md` (Rust part), OPEN QUESTIONS.

---

## Outcome (filled by the orchestrator after the commit)

- Commit SHA:
- CI run:
- Review rounds:
- Follow-ups created:
