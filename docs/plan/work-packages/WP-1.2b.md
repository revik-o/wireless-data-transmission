# WP-1.2b: Crypto vector sets (BLAKE3 digests, Noise fixed-key handshakes, records)

- Owner agent: wdt-test-engineer
- Lane: E exclusive
- Path scope: `tools/vector-generator/`, `docs/protocol/vectors/` (`digests/`, `noise/`, `records/`, the `paths/` long-component cases, README status lines), `.github/workflows/vector-generator.yml` (only if needed)
- Tags: protocol, security
- Depends on: WP-1.2a (7fbe562)
- Size estimate: L, capped at 1,500 changed lines of logic and tests. Generated files and case tables count as data.

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit.

## Approach for the crypto primitives (orchestrator decision)

The generator stays standard-library only and independent of the Rust and Kotlin code.
- Implement the needed primitives in plain Python, from their specifications:
  - BLAKE3 (the BLAKE3 paper and reference specification);
  - X25519 (RFC 7748);
  - ChaCha20-Poly1305 (RFC 8439);
  - SHA-256 and HMAC (`hashlib` and `hmac`, stdlib);
  - HKDF (RFC 5869, already used for `sas/`);
  - the Noise XX handshake for `Noise_XX_25519_ChaChaPoly_SHA256` (Noise specification revision 34).
- Speed does not matter. Correctness is proven only by official test vectors, which the unit tests must pass before any WDT vector is generated:
  - the BLAKE3 `test_vectors.json` from the official BLAKE3 repository (CC0 or Apache-2.0: record the source URL, sha256 and license in the README);
  - RFC 7748 sections 5.2 and 6.1;
  - RFC 8439 sections 2.8.2 and A.5;
  - the cacophony or snow `Noise_XX_25519_ChaChaPoly_SHA256` vectors already in `docs/protocol/vectors/noise/` (check what is there and its license notice).
- If a primitive cannot be made to pass its official vectors, stop and report. Do not add a dependency.

## Scope

1. `digests/` (items 7 and 9):
   - chunk digests at the 8,388,608-byte chunk size, including the zero-byte file;
   - entry digests as PROTOCOL.md defines them;
   - large offsets (a chunk index near 2^32 - 1 and offsets above 4 GiB), described by parameters rather than by megabytes of data. Use a deterministic data generator defined in the README so runners can rebuild the bytes.
2. `noise/` (items 1, 13, 14, 15):
   - fixed-key handshakes with the WDT prologue, payloads and `connectionIntent` from 4.2, including the transcript hash, the SAS input and the split keys;
   - the hostile public key set: check the existing `hostile-public-keys.json` against D-06 and 4.2, and extend it.
3. `records/` (items 3 and 11): record encodings including ChunkEnd with real BLAKE3 digests, malformed records, and stream order.
4. `paths/`: collisions at maximum component length and the 7.9 BLAKE3 `~` suffix for long components (FU-75).
5. `--check` covers the new sets. README status lines are updated.

## Acceptance criteria

1. The official vectors of every primitive pass in the unit tests.
2. Every case the README lists for these sets exists. Give counts per set.
3. Regeneration is byte-identical, and `--check` is clean.
4. The style gate and actionlint are clean.

## Notes from the orchestrator

- If PROTOCOL.md is ambiguous, list the case: the architect answers before commit. Do not guess.
- Report under 20 lines: CHANGED PATHS, official vector results per primitive, counts, ambiguities, commands.
