# Reviews: WP-0.S1a Spike S1, Rust Noise reference peer and Rust crypto throughput

## Engineer report (summary)

- `spikes/S1/desktop/`: standalone Cargo project; `s1-peer` (both roles per the contract, blocking std sockets, `snow` 0.10.3, 2-byte big-endian frames, 30 s read and write timeout after accept) and `s1-benchmark`.
- Tests (22): cacophony (Unlicense) and noise-c (MIT) XX vectors, only the one entry each, vendored unchanged; Rust-to-Rust contract in four library and process combinations; digest mismatch; tamper and replay rejection. Clippy, fmt and the style gate clean.
- Numbers (Ryzen 7 7735U, release, median of 9): transport encrypt 1632 MiB/s, decrypt 1740 MiB/s, both per message 842 MiB/s, BLAKE3 single thread 4556 MiB/s, XX handshake 411 µs in process, 364 µs over loopback; full contract run about 89 ms.
- Contract clarifications sent to WP-0.S1b: digest covers the 1000 bulk payloads only; use port 0 or below 32768; responder first.
- New dependencies (spike only): snow, blake3, sha2 0.11.3, rand 0.10.5, clap, bon, thiserror, serde and serde_json (dev).

## wdt-code-reviewer, round 1

Verdict: REQUEST_CHANGES

Blocking:

- `src/measurement.rs:124-126`, `:147-148` (through `noise_handshake.rs:11-17,29`): handshake timers include static key generation and state building (about 110 of 421 µs in memory); loopback times only the initiator's setup, which is why it looked faster. Build both states before `Instant::now()`, rerun `s1-benchmark --runs 9`, and report key generation as a separate labelled row if wanted. The Kotlin `HandshakeTiming.kt` has the same issue (told to WP-0.S1b).

Non-blocking:

- `src/contract_script.rs:58`: no test of the responder's bulk-count check (mutation passed 22 tests); add 999 messages plus `done` expecting `UnexpectedBulkMessageCount`.
- `src/noise_handshake.rs:39`: reject non-empty handshake payloads (mutation passed).
- `src/contract.rs:3-4`: a wrong prologue passes all Rust tests; use `contract::NOISE_PROTOCOL_NAME` in `tests/noise_vectors.rs:5`; optionally a known-answer test of the contract (fixed keys, prologue, expected handshake hash) shared with S1b.
- `tests/contract_run.rs:15-25`: assert stdout is exactly the two lines.
- `src/frame_codec.rs:19-21` frame copy; `src/measurement.rs:58-59` full path; `TransportThroughput` without builder (cosmetic).
- VERSION_BASELINE.md rows for sha2 0.11.3 and rand 0.10.5 (orchestrator).

Verified: an independent Python Noise XX peer written from the specification interoperates with `s1-peer` in both roles (frame sizes, digest scope, wrong prologue and wrong digest rejected); vectors identical to upstream and mutations of prologue, keys, ciphertexts and hash fail; throughput numbers reproduced within 4 %; hygiene and licenses clean (no GPL; `r-efi` MIT option).

Orchestrator direction: fix the blocking item and all non-blocking code items, including the known-answer test.

## Engineer round 1 fixes (summary)

- Handshake timing: states built before the timer (`perform_handshake` takes a built state; `drive_in_memory_handshake` separate); setup reported as its own row. New numbers (quiet host, median of 9): setup both sides 116 to 118 µs; handshake in memory 297 µs; over loopback (initiator wall time) 326 to 329 µs; throughput unchanged.
- Tests (28): 999 bulk messages plus `done` rejected; wrong-length bulk; non-empty handshake payload rejected; known-answer test (cacophony keys, prologue `WDT-spike-S1`, hash `57d44ff0…4ce3`, reproduced by an independent Python implementation; Kotlin half asserts the same); prologue mismatch fails; stdout exactly two lines. Mutations of the count check, prologue and payload check each fail a test.
- `write_frame` without a copy (`BufWriter`, one write per frame, tested); import instead of full path; `TransportThroughput` builder.

## wdt-code-reviewer, round 2

Verdict: APPROVE

- Blocking item verified: states built before the timer in both modes; setup is its own row. Rerun: setup 117.3 µs, in memory 297.9 µs, loopback 334.9 µs; throughput unchanged.
- All non-blocking items done; mutations M9, M11, M11b, M14, M17, M19, M20 caught; independent Python recomputation of the known-answer hash matches.
- Non-blocking: `src/in_memory_handshake.rs:31-33` hash comparison untested (mutation M21 survives; snow fails first, so no number is wrong); literal `65535` in `tests/failure_handling.rs`.
- Checks: style gate 24 files, 28 tests, clippy, fmt, benchmark, Python peer both roles.

## wdt-security-reviewer, round 1

Verdict: APPROVE (no finding makes the spike's conclusions wrong)

Lessons for WP-1.x (non-blocking):

- N1: `snow` 0.10.3 does not reject an all-zero X25519 result (`resolvers/default.rs:261-268`); BouncyCastle 1.87 `X25519PrivateKeyParameters.generateSecret` throws. A hostile low-order `e` or `s` completes against Rust and fails against Kotlin, and Rust can accept a static key with no private key behind it. Breaks D-06 parity; honest-key interop tests cannot show it. Fix: own `snow` resolver rejecting non-contributory results, plus a low-order conformance vector both sides reject.
- N2: per-read 30 s timeouts restart on each partial read and there is no whole-handshake deadline (PROTOCOL.md 4.2 says 10 s); CROSS_LANGUAGE_NETWORKING.md line 64 has the same flaw (silence must mean no complete record).
- N3: production handshake must check message 1 is exactly 32 bytes with empty payload, bound messages 2 and 3 before decrypting, compare `get_remote_static()` with the QR fingerprint before sending message 3, and check trust after message 3 before any record.
- N4: any Noise error ends the session (snow rolls back handshake state on failure, RUSTSEC-2026-0626); test that a tampered frame closes with `protocolViolation`; the Kotlin implementation must not copy the rollback.
- N5: `cargo deny` floors: snow >= 0.10.2, curve25519-dalek >= 5.1.0, serde_json >= 1.0.157.
- N6: forbid `fixed_ephemeral_key_for_testing_only` outside tests (clippy `disallowed-methods`); Kotlin equivalent only in test fixtures.
- N7: zeroize private keys (`Zeroizing`), no `Debug` on key holders, never in errors.
- N8: reject empty frames and frames shorter than the 16-byte tag; per-message handshake size limits.
- N9: enforce PROTOCOL.md section 8 limits on message counts.
- N10: no rate limit on unauthenticated handshakes; spike README should say loopback or `adb reverse` only.
- N11: broaden tamper tests (messages 2 and 3, tag flip, truncation, prologue mismatch, reordering, through the real connection code).
- N12: release logs omit handshake hash and SAS. N13: BSD-3-Clause attribution for curve25519-dalek and subtle; keep the noise-c MIT notice with copied vectors. N14: constant-time comparison for the QR pairing token.

Threat model notes for the architect (FU-16): identity leak in XX message 2 (DeviceHello and stable fingerprint to any prober, also in Hidden mode); PROTOCOL.md section 8 rate limit and pending-handshake cap and exact handshake message size limits; one low-order key rule under D-06 with a vector; any Noise failure ends the connection; rule for simultaneous connections in both directions.

Checks: 22 tests, clippy, fmt; vendored vectors identical to upstream; advisory database checked by hand (cargo-deny and cargo-audit not installed); snow 0.10.3 source and BouncyCastle 1.87 bytecode read.
