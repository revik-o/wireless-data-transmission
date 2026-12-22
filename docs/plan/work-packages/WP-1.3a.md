# WP-1.3a: Rust `wdt-protocol`: records, control messages, strict JSON, limits, error codes

- Owner agent: wdt-rust-engineer
- Lane: B (desktop)
- Path scope: `desktop/crates/wdt-protocol/`, `desktop/Cargo.toml` and `desktop/Cargo.lock` (only for this crate's dependencies)
- Tags: protocol, security
- Depends on: WP-1.2a to 1.2f (vectors in `docs/protocol/vectors/`)
- Size: capped at 1,500 changed lines of logic and tests.

WP-1.3 is split: 1.3a protocol (this), 1.3b crypto (Noise resolver, key checks, SAS, HKDF, nonces), 1.3c session (handshake, deadlines, trust checks, keepalive, listener, duplicate sessions, section 8 limits), 1.3d fuzz targets and `wdt-eventstream`.

## Scope

Implement in `wdt-protocol`, from `docs/protocol/PROTOCOL.md` (sections 5, 6, 8, 9, 11) and `docs/protocol/schemas/`:
1. Binary record encoding and decoding (section 5): the layout, the 8 MiB rule, `entryIndex` below 10,000,000, the chunk index bound of 2^30-1.
2. Control message types (section 6) and their decoding with the strict RFC 8259 JSON rules plus the mandatory lexical pass (D-76, D-78): repeated names, unknown members, lone surrogates, number rules, UTF-8 byte limits, cross-field rules.
3. Limits (section 8) and error codes (section 9) as typed values.
4. Builders for every type with three or more fields (CLAUDE.md rule 6).
5. Conformance tests that read the vectors from the repository in `cargo test`, with no copy:
   - `messages/` (every file);
   - `records/`;
   - `discovery/payloads.json` and `datagrams.json`, decoding only;
   - `qr/`.
   Every case must pass. A failing case means the code is wrong unless PROTOCOL.md says otherwise. Report any such case.

Existing code in the crate (about 350 lines) may be kept, rewritten or removed.

## Acceptance

- All cases of the listed vector sets pass. Report the counts per file.
- `cd desktop && cargo test --workspace && cargo clippy --workspace --all-targets -- -D warnings && cargo fmt --all --check` passes.
- `cargo deny --locked check` passes.
- The style gate on `desktop/crates/wdt-protocol` is clean.
- New dependencies are at their latest stable version, checked against `docs/research/VERSION_BASELINE.md`. Report them under NEW DEPENDENCIES.

Report in under 20 lines: CHANGED PATHS, vector counts, commands with results, NEW DEPENDENCIES, open spec questions.
