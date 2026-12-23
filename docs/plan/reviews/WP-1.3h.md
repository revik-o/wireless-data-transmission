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
