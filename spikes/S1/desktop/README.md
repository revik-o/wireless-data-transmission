# Spike S1, Rust half (WP-0.S1a)

Rust reference peer for the Noise `XX` spike and Rust throughput numbers. Its own Cargo project, not a member of the `desktop/` workspace. Throw-away code: it informs WP-1.x and is not promoted.

## Commands

| Purpose | Command |
|---|---|
| Build | `cargo build --release` |
| Tests (vectors, contract runs, failure handling) | `cargo test --release` |
| Lint and format | `cargo clippy --all-targets -- -D warnings` and `cargo fmt --check` |
| Responder | `target/release/s1-peer respond --listen 127.0.0.1:4801` |
| Initiator | `target/release/s1-peer initiate --connect 127.0.0.1:4801` |
| Benchmark | `target/release/s1-benchmark --runs 9` |

## Wire contract

As in `docs/plan/work-packages/WP-0.S1a.md`: protocol `Noise_XX_25519_ChaChaPoly_SHA256`, prologue `WDT-spike-S1`, empty handshake payloads, a 2-byte big-endian length prefix on every message, fresh static keys per run.

Script: `ping`, `pong`, 1000 messages of 60000 random bytes, `done`, then the responder sends the 32-byte SHA-256 in one transport message.

Reading of "everything it received" in step 3: the digest covers the payloads of the 1000 bulk messages only, in order. `ping` and `done` are not hashed.

## Behavior of `s1-peer`

- Standard output on success: `handshake-hash <64 lowercase hex>` then `ok`. Nothing else is written to standard output.
- Standard error: the responder writes `listening <address:port>` after binding (useful with port 0), failures write one line `s1-peer failed: <reason>`.
- Exit code 0 on success, 1 on any failure (connection refused, timeout, digest mismatch, malformed message).
- The responder serves one connection and exits. It waits for that connection without a time limit; every socket read and write after accept has a 30 second timeout.
- The initiator does not retry a refused connection. Start the responder first.
- On Linux, ports from 32768 to 60999 are also used for outgoing connections, so a fixed port in that range sometimes fails to bind (`Address already in use`). Use a port below 32768, or `127.0.0.1:0` and read the `listening` line.

## Noise vectors

`tests/vectors/` holds the entries for `Noise_XX_25519_ChaChaPoly_SHA256` of two vector files, filtered from the originals without other changes (one entry each, fixed ephemeral keys, three handshake messages and three transport messages, handshake hash):

| File | Source | License |
|---|---|---|
| `cacophony-xx-25519-chachapoly-sha256.json` | https://raw.githubusercontent.com/mcginty/snow/main/tests/vectors/cacophony.txt (the vectors of the cacophony Haskell library, https://github.com/centromere/cacophony, shipped in the snow repository) | Unlicense (public domain) |
| `noise-c-xx-25519-chachapoly-sha256.json` | https://raw.githubusercontent.com/rweather/noise-c/master/tests/vector/noise-c-basic.txt | MIT, copyright Southern Storm Software, Pty Ltd |

`tests/noise_vectors.rs` replays each vector through `snow` (`fixed_ephemeral_key_for_testing_only`) and compares every ciphertext, the handshake hash on both sides, and the transport messages after the handshake.

## Known-answer handshake

`tests/known_answer.rs` runs the contract handshake (protocol name, prologue `WDT-spike-S1`, empty payloads) with fixed keys and pins the handshake hash. The value was also reproduced by an independent Python implementation of Noise `XX` (`cryptography` library primitives).

| Item | Value (hexadecimal) |
|---|---|
| Initiator static private key | `e61ef9919cde45dd5f82166404bd08e38bceb5dfdfded0a34c8df7ed542214d1` |
| Initiator ephemeral private key | `893e28b9dc6ca8d611ab664754b8ceb7bac5117349a4439a6b0569da977c464a` |
| Responder static private key | `4a3acbfdb163dec651dfa3194dece676d437029c62a408b4c5ea9114246e4893` |
| Responder ephemeral private key | `bbdb4cdbd309f1a1f2e1456967fe288cadd6f712d65dc7b7793d5e63da6b375b` |
| Expected handshake hash | `57d44ff0cc9b2f5d043acabe138422033bb63a6ff4900656a2590734ba9b4ce3` |

## Benchmark rows

- `handshake-setup-both-sides`: generating both static key pairs and building both handshake states. Not part of the handshake rows below.
- `handshake-in-memory`: the three handshake messages of both sides in one thread, states built beforehand.
- `handshake-loopback-tcp`: the initiator's wall time from first write to the finished handshake over loopback TCP, connect and state building excluded. It includes the responder's processing and the network round trips.
- Run the benchmark on a quiet host: with other builds or emulators running, the throughput rows dropped by up to 40 %.
