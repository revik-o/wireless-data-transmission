# WP-1.3p: Rust session: place, order and direction of the pairing messages, rates, own key, crossing starts (Rust 2 of FU-125)

- Owner agent: wdt-rust-engineer
- Lane: B
- Path scope: `desktop/crates/wdt-session/`, `desktop/crates/wdt-crypto/` (only what point 1 needs), lock files if a dependency needs it (none expected)
- Tags: `security`, `protocol`
- Depends on: WP-1.3o (24e4eee), WP-1.2t (vectors, D-94)
- Size: at most 1,500 changed lines. Estimate before you write; if it does not fit, stop with a report and propose the cut (points 1, 2 and 5 first, then 3 and 4)

## Goal

The session layer lets the three code messages and a `pairingRequest` through only at the place, in the order and at the rate that PROTOCOL.md allows, for both roles, and refuses a peer that shows our own key. It knows no code.

## Read first

PROTOCOL.md 4.3, 4.4 rules 1 to 7, 4.5, 4.7 rule 3, 4.8 rule 1, 4.9, 8, section 11 item 19; D-91, D-92, D-94; ARCHITECTURE.md section 4 (duty 5 of the trust store, `PairingAdmission`); `docs/protocol/vectors/README.md` (harness of the scenarios); `docs/plan/reviews/WP-1.3o.md`, "Demands for WP-1.3p"; `docs/plan/reviews/WP-1.2t.md`, "Demands for WP-1.3p".

## Scope

1. One exchange for each session, taken atomically; a failed start uses it up and closes the session. No start when the session is closed, unbound, after a decision or a `pairingResult`, or on `presence`, `transferData` or token sessions. The end of the session drops the exchange. `NoiseSession::handshake_hash()` is no longer public.
2. Order: `sasNonce` counts only after the own `sasCommitment` is queued, `sasReveal` only after the own `sasNonce`. The first value stays; anything else is `unexpectedMessage` and is not delivered. In QR pairing the three messages are `unexpectedMessage` for both roles: the initiator that sent a token must know it too (today only the responder does), and the test at `session_guard.rs:415` is inverted. After a `pairingResult`, sent or received, every message of the exchange is `unexpectedMessage`, also the first of its kind.
3. Lines a to d of the checks of a `pairingRequest` (4.8 rule 1) in their order. A repeat is only a second request on the session of its attempt. Line b takes only the token that admitted the session; today `session_guard.rs` lets any valid token skip the rate. The session layer only looks at the token, the pairing service uses it. A token session takes no first request without a token: `untrustedPeer` before the rate is checked, then the close (today `pairingRejected`).
4. Rates (section 8): unknown devices 3 a minute for each fingerprint and 10 in total, offers and pairing requests together; trusted devices 3 a minute for each fingerprint, outside of the 10; what counts and what does not; `rateLimited`, then the close. `PairingAdmission` is a small interface, answered from memory without waiting: is this the expected crossing request (true once for each start; false once the own `sasNonce` is queued, also after `duplicateSession`, and while the fingerprint of the picked device is unknown), are strangers paused. The pause itself, the pairing place, the timers of the attempt and the notice are WP-1.3q.
5. Own key (4.3): as the responder `untrustedPeer` as the only record, then the close, for each purpose, also with a valid token and with visibility `everyone`; as the initiator an abort after message 2 with `remoteKeyMismatch`, also when the own fingerprint is the expected one.
6. 4.7: two `control` sessions without a first message that were opened by different devices both stay; the same device opening a second one replaces the first.
7. The scenario harness plays `own-key.json` completely and the new pairing files as far as the session layer decides them, also as the responder (today it is the initiator only). Say for each file how many cases are decided here and how many wait for WP-1.3q, and assert both numbers.
8. FU-131: the TCP tests of `wdt-session` run the 5-second handshake limits on the real clock and can fail on an overloaded machine. Give those tests, not the product, a longer limit by configuration, unless a test is about the limit itself.

Not here: the pairing service (WP-1.3q), offers and the gate of the sender (WP-1.6), the clock that counts sleep (FU-136).

## Tests

- Each demand of `reviews/WP-1.3o.md` has a test in both roles. A race: 1,000 rounds in which two tasks start the exchange of one session, exactly one gets it.
- Planted defects in a scratch copy, one at a time: two exchanges for a session; a second value replaces the first; `sasReveal` before the own nonce accepted; a token session that takes another valid token; checks b and d or c and d exchanged; a trusted device counted among the strangers; a repeat on a new session ignored; the own key accepted with a token; a `sasNonce` after a `pairingResult` delivered; a request without a token taken on a token session; the crossing answer true after the own `sasNonce`; separate counters for offers and requests. Report caught of planted.

## Acceptance

- `cargo test --workspace` without a failure, clippy for Linux and `x86_64-pc-windows-msvc` (`CARGO_FEATURE_PURE=1`), fmt, `cargo deny --locked check`, fuzz build with `--locked`, style gate.
- One fixed set of 20 runs of the session tests on a quiet machine: 20 of 20. A failure is recorded with its output and load, and never repeated until it passes.
- No git writes, no planted defect left in the checkout. Report under 35 lines: what was built, what a peer can still do until WP-1.3q, case numbers, planted defects, NEW DEPENDENCIES, SHARED FILE CHANGES PROPOSED, CHANGED PATHS.
