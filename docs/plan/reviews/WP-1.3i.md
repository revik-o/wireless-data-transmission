# Reviews: WP-1.3i

## Engineer report summary (wdt-rust-engineer, 2026-12-24)
- All six scope items done. A full queue is backpressure without a timeout; all watched events end a blocked session; withdrawn records are dropped (`record_withdrawal.rs`, `session_inbound_stream.rs`).
- API changes: `subscribe()` returns `SessionInboundStream`; phase Closed no longer waits for the consumer; dropping `SessionConnection` closes the session but keeps queued records, `close()` drops them.
- Vectors: messages 36 files, 378 cases; all 25 first-record cases also run through the real handshake and reader. Left for later: transfer machine cases, discovery parsing limits, `text/peer-text.json`.
- Planted defects 43 of 44; the survivor (`==` for `ct_eq` in PairingToken) changes timing only.
- 615 workspace tests, clippy, fmt, cargo deny, fuzz build and 22 unit tests, 60 s fuzz on two targets without findings, style gate pass.
- `subtle` 2.6.1 (BSD-3-Clause) becomes a direct dependency of wdt-protocol; it was already in the lock file and VERSION_BASELINE.
- Outside the brief's paths: one line in `desktop/fuzz/Cargo.lock`, needed by the `--locked` fuzz build. Accepted.
- Follow-ups named: the read loop polls frames before the binding and pairing deadlines, so a flood might delay them (older than this WP); `CallCommand`, `ClipboardItem` and `Record` still derive `Debug`.
