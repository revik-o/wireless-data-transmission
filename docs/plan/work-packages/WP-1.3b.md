# WP-1.3b: Rust `wdt-crypto`: Noise XX, key checks, SAS, HKDF, transport nonces

- Owner agent: wdt-rust-engineer
- Lane: B (desktop)
- Path scope: `desktop/crates/wdt-crypto/`, `desktop/Cargo.toml`, `desktop/Cargo.lock`, `desktop/clippy.toml` (only the `disallowed-methods` entry below)
- Tags: protocol, security
- Depends on: WP-1.3a (bb787f6)
- Size: cap 1,500 lines of logic and tests.

## Scope (PROTOCOL.md sections 2, 4.2, 4.4, 5; D-06; MASTER_PLAN WP-1.3 amendment)

1. `Noise_XX_25519_ChaChaPoly_SHA256` on `snow` 0.10.3 with an own resolver that applies both hostile public key checks (canonical u-coordinate and low-order / all-zero DH output) at the step the vectors give (`ee`, `es`, `se`, both roles).
2. The WDT prologue, payloads, handshake hash, split keys; one `split()` only, with handshake state wiped after it.
3. Transport cipher states with the nonce rule: nonce 2^64-1 is never used, a frame after 2^64-2 is not decrypted, the refusal is `nonceExhausted`, enforced by our own counter, not by `snow`.
4. SAS (RFC 5869 HKDF, six digits) and fingerprints as PROTOCOL.md defines.
5. Key holders: `zeroize`, no derived `Debug`. `fixed_ephemeral_key_for_testing_only` goes into clippy `disallowed-methods` outside tests.
6. Conformance tests reading from `docs/protocol/vectors/` in `cargo test`, no copy: `noise/` (official vectors, fixed-key handshakes, hostile keys, transport nonces), `sas/`. Every case passes as written; a failing case is reported, not special-cased.
7. A nonce vector produced by `snow` itself, compared with ours.

Handshake deadlines, trust checks, the listener and session limits belong to WP-1.3c.

## Acceptance

- All cases of the listed sets pass; report counts per file.
- `cd desktop && cargo test --workspace && cargo clippy --workspace --all-targets -- -D warnings && cargo fmt --all --check`; style gate clean on `desktop/crates/wdt-crypto`.
- New dependencies at latest stable (check `docs/research/VERSION_BASELINE.md`), listed under NEW DEPENDENCIES.
- Every new file `git add -N`.

Report under 15 lines: CHANGED PATHS, counts, commands, NEW DEPENDENCIES, spec questions.
