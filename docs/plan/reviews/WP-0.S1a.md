# Reviews: WP-0.S1a Spike S1, Rust Noise reference peer and Rust crypto throughput

## Engineer report (summary)

- `spikes/S1/desktop/`: standalone Cargo project; `s1-peer` (both roles per the contract, blocking std sockets, `snow` 0.10.3, 2-byte big-endian frames, 30 s read and write timeout after accept) and `s1-benchmark`.
- Tests (22): cacophony (Unlicense) and noise-c (MIT) XX vectors, only the one entry each, vendored unchanged; Rust-to-Rust contract in four library and process combinations; digest mismatch; tamper and replay rejection. Clippy, fmt and the style gate clean.
- Numbers (Ryzen 7 7735U, release, median of 9): transport encrypt 1632 MiB/s, decrypt 1740 MiB/s, both per message 842 MiB/s, BLAKE3 single thread 4556 MiB/s, XX handshake 411 µs in process, 364 µs over loopback; full contract run about 89 ms.
- Contract clarifications sent to WP-0.S1b: digest covers the 1000 bulk payloads only; use port 0 or below 32768; responder first.
- New dependencies (spike only): snow, blake3, sha2 0.11.3, rand 0.10.5, clap, bon, thiserror, serde and serde_json (dev).

## wdt-code-reviewer, round 1

Pending.

## wdt-security-reviewer, round 1

Pending.
