# WP-1.3u: Rust session follows the texts of 2026-12-29: refusal in the preamble, start of the 10 seconds, token only to a checked key, key pair lease

- Owner agent: wdt-rust-engineer
- Lane: B
- Path scope: `desktop/crates/wdt-session/`, `desktop/crates/wdt-crypto/` only if the key pair needs it
- Tags: `security`, `protocol`
- Depends on: WP-1.3p. Before WP-1.3q
- Size: at most 800 changed lines, tests included

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. The engineer does not commit.

## Goal

The Rust session layer matches the Kotlin one and PROTOCOL.md in five points that the reviews of WP-1.4c1a and WP-1.4c1b1 found.

## Read first

PROTOCOL.md 4.1 rule 4, 4.2 rule 2, 4.3, 4.5, 4.9, section 5 rules 3, 7 and 8, section 11 item 32; ARCHITECTURE.md section 4 duty 3; `reviews/WP-1.4c1a.md` (SN1, SN2, N8), `reviews/WP-1.4c1b1.md` (SB1, SN1), `reviews/D-95.md` (N6).

## Scope

1. After the preamble statuses `01` and `02` the responder does not end its own direction. It discards until the peer's end, the 513th byte, 5 s after the 8 bytes were handed to the socket, or the end of the 10 s phase, then always closes with a reset. The outcome stays the refusal. The connection keeps its place as a pending handshake until the socket is closed and is none of the 8 closing ones. `close_a_stranger` does not fit, because it ends the own direction.
2. The 10 s of the handshake phase count from the return of `accept` or `connect`, not from the start of the handshake code. When they are over before that code runs, it sends nothing.
3. An initiator with a pairing token needs an expected fingerprint: the constructor refuses the other combination (`initiator_handshake.rs`, `may_only_pair`).
4. The result of an initiator does not say full trust for an unknown or unverified responder; "unverified, pairing only" stays visible to the caller.
5. The responder compares the removal count right after its trust check, so that a removal during the check gives `untrustedPeer` and not a `deviceHello`.
6. `begin_noise` in both roles returns the fingerprint and not the `Arc<StaticKeyPair>`; the handshake drops its `Arc` as soon as the Noise state is built.

Optional, small, from FU-142 (drop them when the size cap is near, and say so): dropping the `SessionConnector::connect` future during a handshake ends with a plain close, Kotlin resets; the caller's `local_device_hello` version is never compared with the highest version, Kotlin refuses it in `build()`; the test in `stranger_tests.rs` where the consumer goes away gets a case with a stranger (reset, PROTOCOL.md section 5 rules 8 and 9).

## Tests

- Item 32 for `01` and `02`, on virtual time and over real TCP on Linux and Windows: an honest peer reads the 8 bytes, once for each status; the 512th and the 513th byte; a silent peer; the end of the 10 s that comes first; the place is held until the socket is closed. Windows runs in CI: say what was not run locally.
- A connection that waited 8 s for its task has 2 s left; one that waited 10 s sends nothing.
- A man in the middle never sees the token; the combination is refused before a byte is sent.
- The store's `Arc` is the only one left once Noise has started; a reset during a handshake still gives `untrustedPeer`.
- One planted defect for each scope point, in the existing scratch build folder; report caught of planted.

## Acceptance

- `cargo test --workspace`, clippy for Linux and `x86_64-pc-windows-msvc` (`CARGO_FEATURE_PURE=1`, the three crates), fmt, `cargo deny --locked check`, fuzz build with `--locked`, style gate; one fixed set of 20 runs of the session tests, 20 of 20. A failure is recorded with output and load, never repeated until it passes.
- No git writes except intent-to-add. No new build folder in `/tmp`. Report under 25 lines with CHANGED PATHS.
