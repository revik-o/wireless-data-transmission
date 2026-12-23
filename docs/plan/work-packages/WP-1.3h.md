# WP-1.3h: Rust follows the PROTOCOL revision "2026-12-23, WP-1.4a" (D-81)

- Owner agent: wdt-rust-engineer
- Lane: B
- Path scope: `desktop/crates/wdt-protocol/`, `desktop/crates/wdt-session/`, `desktop/fuzz/fuzz_targets/` (only if a public decoder API changes)
- Tags: protocol, security
- Depends on: WP-1.2k (vectors)

## Scope (PROTOCOL.md sections 1.3, 5, 6.2; D-81)

1. `lexical_scan.rs`: a member name with an unpaired surrogate never equals a known name (A1). The scan returns `type` and `transferIdentifier` with the readability rule of A7: exactly once at top level, in UUID form.
2. `session_reader.rs`: drop the serde_json re-parse and use the members from the scan. An `error` with only a lexical fault is handled as `internalError`, with its identifier if readable, and is never answered.
3. `stream_order_checker.rs`: check order of A6 (limits, session, stream order, listing, entry), state changed only after all checks; on stream 0 an unlisted entry is `protocolViolation` at once (T1); a waiting data stream keeps exactly one record and changes no state (T2).
4. Vector suites read the new members `streamIndex` and `readableTransferIdentifier`; every case passes as written, pinned counts updated.
5. A session test over the real reader: a lexically bad `error` is not answered.

## Acceptance

`cd desktop && cargo test --workspace && cargo clippy --workspace --all-targets -- -D warnings && cargo fmt --all --check`; in `desktop/fuzz` build, clippy and unit tests; a 60 second campaign of `record_decoder` and `control_message_decoder` without findings; style gate clean on `desktop`. Report under 20 lines: CHANGED PATHS, vector counts, commands, spec questions.
