# WP-1.3g: Rust `wdt-session` hardening (FU-85) and the decision deadline

- Owner agent: wdt-rust-engineer
- Lane: B (desktop)
- Path scope: `desktop/crates/wdt-session/`, `desktop/crates/wdt-protocol/` (`pairing_token.rs` only)
- Tags: protocol, security
- Depends on: WP-1.3f (6ba396e); uncommitted WP-1.2j vectors and PROTOCOL revision "2026-12-24, FU-85" in the working tree (do not edit them; committed together with this WP)

## Scope

1. responder_handshake.rs:91-92: derive the scope from the single standing read; no second read.
2. session_reader.rs:87,159: `biased` select with revocation and displacement first, and a standing check before data, malformed and unsupported paths, so a revoked or displaced session processes no further record.
3. session_registry.rs:137,144: `rebind` returns Err when its own registration was already displaced.
4. Identity: the listener and connector must not keep answering with an old key after a reset. Expose what the composition root needs (for example the key pair comes from the trust view per handshake, or a rebuild hook), and test that a handshake after a reset uses the new key or is refused.
5. `PairingToken`: `Debug` prints a redacted form; equality used for tokens is constant time. `LocalTrustView::is_pairing_token_valid` contract states constant time (in the trait's test fake too).
6. Build the local address gate inside the crate so release builds cannot pass a loopback-allowing closure; loopback stays `#[cfg(test)]`.
7. Windows listeners set SO_EXCLUSIVEADDRUSE (socket2), compiled and clippy-clean for the Windows target if you can check it.
8. PROTOCOL "2026-12-24, FU-85": the 120 s decision deadline for an offer from an unknown session if the session layer owns that timer; otherwise expose the hook and say where it belongs. Pings never extend a waiting-state deadline. Run the three new `trust.json` cases if the harness can express `localState` for them; otherwise report.

## Acceptance

`cd desktop && cargo test --workspace && cargo clippy --workspace --all-targets -- -D warnings && cargo fmt --all --check`; style gate clean; new files `git add -N`. Keep temp output small. Report under 12 lines.
