# WP-1.3o: Rust: the messages and the exchange of the six-digit code, old derivation removed

- Owner agent: wdt-rust-engineer
- Lane: B
- Path scope: `desktop/crates/wdt-protocol/`, `desktop/crates/wdt-crypto/`, `desktop/crates/wdt-session/`, lock files if a dependency needs it (none expected)
- Tags: `security`, `protocol`
- Depends on: WP-1.2s (vectors, 4fce3fc), WP-1.3r (committed first, same crates)
- Size: at most 1,000 changed lines (OR-4 rule 5); stop with a report before passing it

## Goal

Rust knows the three messages of the code exchange and can run the exchange as a value without a network. No code can be made from the handshake hash alone any more, in any crate.

## Read first

D-91 points 1 to 3 and D-06 rule 10; PROTOCOL.md 4.4 (formulas, rules 1 to 4, 6 and 7), the three rows in section 6, the `control` row in 4.9, section 11 item 35; `docs/protocol/vectors/README.md` lines on `sas/`, the three schemas and the code exchange of the scenarios; `docs/plan/reviews/WP-1.2s.md` (the list of what fails today).

## Scope

1. `wdt-protocol`: `sasCommitment`, `sasNonce`, `sasReveal` with their one member of 64 lowercase hex characters, as the schemas say; encode and decode; the message vectors run them (45 mismatches today).
2. `wdt-crypto`, the exchange as types, so that a wrong order does not compile or cannot give a code:
   - Responder: draws its nonce, gives the commitment; takes the initiator's nonce and gives the reveal and the code together. There is no way to get the code or the reveal before the initiator's nonce is there.
   - Initiator: takes the commitment, only then draws its nonce and gives it; takes the reveal and gives the code, or a typed error for a commitment that does not match. After a mismatch no code can be had.
   - Each step consumes the value before it. Each side uses its own handshake hash. Both labels are constants, as bytes of 21 and 10.
   - The nonces come from the generator of the operating system, through the same source as the identity key. A generator that fails is a typed error and gives nothing. An injected source exists in test code only and cannot be reached from another crate's production code.
   - Nonces are wiped on drop. No nonce, commitment input or code appears in `Debug`, an error or a log.
3. Removed: `SasCode::from_handshake_hash`, `NoiseSession::sas_code`, the `sas_code` fields of the session and handshake types, the label "WDT SAS v1". `SessionConnection` offers what the exchange needs instead (the handshake hash, or a function that starts the exchange for its role; prefer the second, so that nobody can take the wrong role). Say which one you chose and why.
4. `wdt-session`: the three messages belong to `control` sessions and have a direction (`MessageFamily`, `MessageDirection`). Today an unknown message falls into the family `Presence` through `_`; list the variants so that a new message does not compile until somebody decides.
5. The harness of the scenario vectors: `sendSas`, `sasMessage`, `localState.shownCode` (README, "code exchange"), so that `trust_scenario_vectors` passes again and the pairing cases that the session decides stay at 21. A failed check of the reveal fails the case. Expected by an emulation, not run: 43 decided trust cases. Report the real numbers and explain a difference; never lower an assertion only to pass.

6. Two leftovers of the security review of WP-1.3r (`reviews/WP-1.3r.md`): N2, a Windows test over real TCP with a keepalive of 1 s and an idle stranger that still expects the yes and a normal end; N3, a guard test that `unsafe` in `wdt-tcp-acknowledgement` stays in its Windows file. Path scope for these: `crates/wdt-tcp-acknowledgement/`, `crates/wdt-platform-clock/tests/`.

Not here (WP-1.3p and WP-1.3q): the order and place of the messages on a session, one exchange for each session, timers, rates, the pairing place, the pause, the gate of the sender, the refusal of our own key. Name in the report what a peer can do with the three messages until then.

## Tests

- `sas/codes.json` (12 cases, commitment, `sasBytes`, number, code, both forms), a new runner for `sas/commitment-checks.json` (2 valid, 10 refused), `noise_handshake_vectors` without the code. Each runner asserts how many cases it ran.
- Item 35 as far as it belongs to the exchange types: the attacks of a device in the middle from each of its four places as tests with an injected random source, 1,000 exchanges with different nonces, a failing generator, a second use of a step (does not compile, or a typed error).
- Two exchanges over a real loopback session give the same code on both sides; two sessions of the same devices give different codes.
- Planted defects, one at a time in a scratch copy: nonces exchanged, a label missing or wrong, the hash left out of the commitment, the check of the commitment skipped or done over a part, the initiator's nonce drawn before the commitment, the code offered after a mismatch, the direction of one message wrong. Report caught of planted.

## Acceptance

- `cargo test --workspace` with no failure: the four suites of WP-1.2s are green. Clippy for Linux and for `x86_64-pc-windows-msvc`, fmt, `cargo deny --locked check`, the fuzz crate builds with `--locked` and its seeds and dictionaries know the three messages if they list message types, style gate.
- A search for `from_handshake_hash`, `WDT SAS v1` and `sas_code` in `desktop/` finds nothing of the old derivation.
- 20 repeated runs of the session tests without a failure.
- No git writes. Report under 30 lines: what was built, the numbers of cases, planted defects, NEW DEPENDENCIES, SHARED FILE CHANGES PROPOSED, CHANGED PATHS.
