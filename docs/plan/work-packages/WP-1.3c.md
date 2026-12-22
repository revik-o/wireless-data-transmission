# WP-1.3c: Rust `wdt-session`: connection, handshake driver, trust checks, keepalive, limits

- Owner agent: wdt-rust-engineer
- Lane: B (desktop)
- Path scope: `desktop/crates/wdt-session/`, `desktop/crates/wdt-crypto/` (FU-81 items only), `desktop/Cargo.toml`, `desktop/Cargo.lock`, `desktop/clippy.toml`
- Tags: protocol, security
- Depends on: WP-1.3a, WP-1.3b (1235d08)
- Size: cap 1,500 lines of logic and tests. If it will clearly exceed, stop after items 1 to 4 and report.

## Scope (PROTOCOL.md 4.1 to 4.9, 5, 6.2, 8, 9; D-06; MASTER_PLAN WP-1.3 amendment)

1. Preamble exchange (4.1) and the handshake driver over TCP on `wdt-crypto`: one deadline per frame (5 s) and the 10 s phase, `deviceHello` only after the trust decision, prologue and `connectionIntent` binding.
2. Trust checks (4.3, 4.9): the trust table, session purposes, the initiator key check with `remoteKeyMismatch`, re-check per message, removal and reset behaviour.
3. Listener per visibility (4.6), local address check from `wdt-protocol`, duplicate sessions (4.7), the section 8 limits (connections per address, pending handshakes, unknown sessions, rate limits incl. the valid-token bypass).
4. Session framing: records and control messages through `wdt-protocol`, `TransportDecryptionFailed` as `protocolViolation`, message 3 payload error as `handshakePayloadInvalid`, error handling per 6.2, keepalive and silence timers.
5. FU-81: cipher refuses all calls after a failed open; clippy disallow `dangerously_get_raw_split`, `into_transport_mode`, `into_stateless_transport_mode` outside noise_handshake.rs; fingerprint takes `&[u8; 32]` and the handshake vector test checks fingerprint fields; process sets RLIMIT_CORE=0 and PR_SET_DUMPABLE=0 at session start (or a helper the app calls; say which).
6. Tests: `noise/handshake-limits.json` through the real connection code (tamper, trickle, deadlines with a test clock), the `scenarios/` trust and pairing cases that the session layer alone can decide, and loopback TCP tests. Every vector case used passes as written; report any that cannot run yet and why.

## Acceptance

- `cd desktop && cargo test --workspace && cargo clippy --workspace --all-targets -- -D warnings && cargo fmt --all --check`; style gate clean on the scope; new files `git add -N`.
- New dependencies at latest stable per `docs/research/VERSION_BASELINE.md`.

Report under 15 lines: CHANGED PATHS, vector counts, commands, NEW DEPENDENCIES, spec questions.
