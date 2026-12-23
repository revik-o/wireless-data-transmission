# WP-1.3f: Rust `wdt-session` admission completion (FU-83)

- Owner agent: wdt-rust-engineer
- Lane: B (desktop)
- Path scope: `desktop/crates/wdt-session/`, `desktop/crates/wdt-protocol/` (scanner export only), `desktop/Cargo.toml`, `desktop/Cargo.lock`
- Tags: protocol, security
- Depends on: WP-1.3c, WP-1.3e; uncommitted WP-1.2i vectors in the working tree (committed together with this WP)
- Size: cap 1,500 changed lines. If it will clearly exceed, finish items 1 to 5 and report.

## Scope (PROTOCOL.md revision entry "2026-12-23, WP-1.3c" first, then 4.2, 4.3, 4.6, 4.8, section 8; vectors README)

1. `connectionIntent` `pairingToken`: decode it, allowed only with purpose `control`, else `handshakePayloadInvalid`. `connection_intent_vectors.rs` reads the case count from the file instead of asserting 15; all 37 cases pass.
2. Export the wdt-protocol lexical scanner so `ConnectionIntent` detects repeated member names in nested unknown members and nesting deeper than 8.
3. Reserved token slot: a session whose intent carries a token valid on this device is admitted beyond the 4 unknown-session slots and does not count; its `pairingRequest` with a different token gets `pairingResult` false `pairingRejected`, and the token stays valid.
4. Identity generation in `LocalTrustView`: the trust store changes first, then the broadcast; a reset raises the generation; `admit()` and the Lagged path check it; a handshake from an older generation gets `error untrustedPeer`, then close. A reset closes every session including unknown pairing sessions.
5. Session registry: the section 8 limit of 8 concurrent sessions per peer, wiring of the 4.7 duplicate rule, the per-message direction check (sender-only and receiver-only messages, scope of the initiator).
6. Listener per 4.6: one socket on the announced port per local IPv4 address the local-address rule allows, never 0.0.0.0, rebound when interfaces change (an interface source trait; the platform implementation comes later). Loopback only through a test-only option of the composition root, absent from release builds (`#[cfg(test)]` or a `test-support` feature used only as a dev-dependency). Run `qr/listener-addresses.json` (16 cases) against the address selection.
7. Wire `SessionPhaseTracker` and publish handshake failures as `sessionClosed` trace events.
8. Run every new trust and pairing scenario the session layer can decide, using `localState.unknownSessions.count` and `localState.listener.open`. Report which cannot run yet and why.
9. Small items: the exact Pong-count assertion in the trust-removal test; a writer standing check before each send; on a full priority channel, prefer the revocation's `untrustedPeer` over Finish.

## Acceptance

`cd desktop && cargo test --workspace && cargo clippy --workspace --all-targets -- -D warnings && cargo fmt --all --check`; style gate clean on the scope; new files `git add -N`. Report under 15 lines: CHANGED PATHS, vector counts, commands, NEW DEPENDENCIES, spec questions.
