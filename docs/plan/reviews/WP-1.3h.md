# Reviews: WP-1.3h

## Engineer report summary (wdt-rust-engineer, 2026-12-23)
- All five scope items done. New `ControlMessage::receive` (one lexical scan gives kind and identifier); `StreamOrderChecker` built with session kind and stream index, manifest per call, `accept_waiting_record`. While waiting it refuses every record, Ping included.
- Vectors: stream-order 42, records 81, frames 7, messages 353 in 35 files (47 with `readableTransferIdentifier`), all pass.
- Planted defects 27 of 27 caught, including each identity field of the open chunk and a restored serde_json re-parse.
- Fuzz 60 s each, 0 findings: record 3,137,228 runs, control message 1,789,802 runs.
- 585 workspace tests, clippy, fmt, fuzz unit tests, style gate pass.
- Not done: the `wdt-session` vector runners still stop at the first failure.

## Open question for wdt-architect
- A1 During the handshake (`handshake_channel.rs`, `read_device_hello`), a malformed `error` from the responder gives `ProtocolViolation`; 6.2 rule 4 suggests `RefusedByPeer(internalError)`, 4.3 can be read either way. It is never answered. Unchanged; proposed default: follow 6.2 rule 4.

## wdt-code-reviewer (opus), round 1: APPROVE
Kotlin against Rust on the same generated input: 120,000 stream sequences and 200,000 JSON bodies, 0 differences. Planted defects 34 of 36 caught; the survivors are R1 and R2. Decoder cost: no slower path (old and new code in parallel on the same corpus; the lower count came from the young corpus). Worst body near 65 KB: 2.0 ms.

Non-blocking (R1 and R2 are added before the commit):
- R1 `wdt-session/src/session_reader.rs`, `handle_malformed_message`: no test names a different transfer than the bound one. Expect a session-level `malformedMessage` without identifier and no `MalformedTransferMessage`. Older than this WP.
- R2 `wdt-protocol/src/stream_order_checker.rs`, `accept_waiting_record`: no test for a waiting ChunkEnd; the digest result of a zero-byte file that had to wait could be lost. Expect `ChunkVerified`, and `ChunkDigestMismatch` with a wrong digest. Kotlin lacks this test too (WP-1.4a2).
- R3 `accept` on a waiting stream returns `Err(InvalidValue)`, like a protocol violation; Kotlin throws IllegalStateException. Note for the WP-1.6 and WP-1.7 briefs.
- R4 `ControlMessage::decode` hides whether a malformed message was an `error`; session code should use `receive`.

For wdt-architect:
- A1 fact: `read_device_hello` uses `decode`; `receive` would show the malformed `error` directly.
- A2 (older than this WP, by reading) section 5: a waiting stream still answers Ping and the wait has no timeout, but `session_connection.rs` has a 64-item inbound queue. Once full, the reader blocks in `deliver`, answers no Ping and ends the session with `WriteStall` after 60 s. One stream may have 32 MiB outstanding, so a sender can fill it. Decide what holds.

## Tests added after round 1 (2026-12-23)
- R1 and R2 have tests; each planted defect fails its test. No production change. 587 workspace tests, clippy, fmt, style gate pass.

## wdt-security-reviewer (opus): APPROVE (WP-1.3h and the N fixes of WP-1.4a, 30f011e)
A7 fixed, no reply loop, a malformed message fails only the bound transfer, D-81 gives a peer no new way to harm another peer, N1, N2, N4, N5 and N6 fixed (Kotlin by reading).
- S1 (inferred) an `error` is delivered with whatever identifier it names. WP-1.6 and WP-1.7 must look transfers up by (session fingerprint, identifier), with a test where peer B names peer A's transfer.
- S2 if `accept_waiting_record` refuses, the checker forgets the record and would accept the next one, in both languages. The caller must end the session on every refusal.
- S3 PairingToken's `text` is public in Kotlin; later code compares tokens, never `.text`. D-06 rule 7 and ARCHITECTURE.md:35 still place the comparison in `core/crypto`; it lives in `core/protocol`. Architect updates the text.
- A2 rated LOW, not a blocker for the push, to be settled before WP-1.6 and WP-1.7. Probe: 64 undrained records, Ping answered; 65, not answered and `WriteStall`. Only a trusted device with an accepted transfer can cause it on a waiting data stream; no data is lost. An honest sender can hit it when the manifest lags. Kotlin's planned queue of 16 would fill after about 1 MiB.
- S4 (probe, older than this WP, LOW) while `deliver` in session_reader.rs blocks, only a trust revocation is noticed: an unknown device held an undrained session for 61 s instead of the 10 s binding deadline. `deliver` must also watch the binding and pairing deadlines, displacement and writer failure.
