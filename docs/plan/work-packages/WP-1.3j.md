# WP-1.3j: Rust session layer follows D-83 (closing a session, revocation, presence)

- Owner agent: wdt-rust-engineer
- Lane: B (desktop)
- Path scope: `desktop/crates/wdt-session/`; `desktop/crates/wdt-protocol/` only for the new limits and timeouts
- Tags: protocol, security
- Depends on: WP-1.3i (a3d9306), D-83. Blocks WP-1.6 and the first WP that opens presence sessions.
- Size: estimate 350 to 500 lines with tests, hard stop at 1,000

## Scope (PROTOCOL.md 4.3, 4.7, 4.8 rule 5, 5 "Closing a session", 7.5 step 9, 7.14, 8, 11 item 32; D-83; ARCHITECTURE.md section 4)

1. Graceful close and abort replace `close()`. Graceful sends the own queue first and then the last `error`; the last `error` does not compete for a place in the queue. A record sent after the request is refused to the caller.
2. Limits after a close request: 5 s per record, 30 s for all writing, then 5 s for the peer's end. A peer that does not read costs no task or socket beyond that.
3. Revocation and every `untrustedPeer`: own queue dropped, closing records only. A control session bound to a transfer sends `transferCancel` before the final `error`.
4. Abort at once for a protocol violation, a failed session and a replaced session. The own queue is dropped when the peer closes.
5. An outgoing `presence` session sends message 3 only if the peer is trusted by pairing at that moment, otherwise `RefusedLocally(UntrustedPeer)`. `transferData` is unchanged.
6. A trust notification only wakes the session, which then compares the count and the identity generation. A public query tells the consumer whether trust was removed.

Tests that pin the old behavior are replaced, not adapted silently; the report names each one with its reason (known: `closing_a_session_skips_its_queued_records`, `the_five_seconds_after_a_close_request_cover_all_queued_records_together`).

## Tests that prove something

Every sentence of section 11 item 32 has a test with a paused clock. Plant one defect per rule and per limit in a scratch copy under `~/.cache/wdt-wp13j`; report caught of planted and name survivors. No test may hang. Session tests 200 runs with mixed thread counts.

## Acceptance

`cd desktop && cargo test --workspace && cargo clippy --workspace --all-targets -- -D warnings && cargo fmt --all --check && cargo deny --locked check`; build of `desktop/fuzz`; style gate on `desktop`. Report under 25 lines.
