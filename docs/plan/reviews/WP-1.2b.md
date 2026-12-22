# Reviews: WP-1.2b, crypto vector sets

What changed:
- Plain-Python BLAKE3, X25519, ChaCha20-Poly1305 and Noise XX, written from their specifications. Generation first runs their official vectors:
  - the official BLAKE3 vectors (CC0 or Apache-2.0);
  - the RFC 7748 and RFC 8439 vectors;
  - the noise-c (MIT) and cacophony (Unlicense) vectors.
- New sets `digests/` (36), `records/` (records 66, frames, stream order 31), `noise/` (198 cases, including hostile keys in one `cases` array, handshakes, transport nonces and handshake limits), and `paths/` long components (42) and long collisions (21).
- Architect answers in PROTOCOL.md (revision "2026-12-22, WP-1.2b"), vectors/README.md and the D-78 status note:
  - the highest chunk index is 2^30-1;
  - the `~` tag hashes the received name;
  - an extension has at most 16 code points, and the collision suffix always fits;
  - the destination limit depends on the platform;
  - the preamble version byte counts only with status 00;
  - a DataSegment length violation is detected per segment, before any write;
  - `nonceExhausted` at 2^64-1;
  - `waitsForEntry`, and an entryIndex of 10,000,000 or more is an immediate violation;
  - the 7.8 limit of 255 bytes comes first, and the length rule is defense in depth, reachable through reserved-name growth and the sender's invalid-UTF-8 rewrite (one tag).
- Size: about 2,100 lines of logic, tests and case tables. The tables count as data. The overrun is recorded here.

## wdt-code-reviewer (opus)

The primitives were cross-checked against the crates blake3 1.8.9, snow 0.10.3 and chacha20poly1305 0.11, with 0 mismatches.

- Round 1, REQUEST_CHANGES:
  - a deviceHello was missing from a valid deadline case;
  - generation did not run the official vectors;
  - the long-collision overflow was a spec gap;
  - `nonceExhausted` was not in the spec;
  - `aad` was abbreviated;
  - there were unused fields;
  - the records README had no rule for cases without a manifest.
- Round 2: everything above was fixed. Two items were left, the `aadHex` rename and short-name extension cases. Both are mechanical, and the orchestrator confirmed them by grep and the tests.
- Delta check after the security fixes, REQUEST_CHANGES: the invalid-UTF-8 rewrite cases only used lone bytes. Truncated and overlong sequences were added (`e2 82 41`, `f0 9f 98`, `c0 af`); the orchestrator confirmed them by grep and 102 passing tests.

## wdt-security-reviewer (opus)

Handshakes, hostile keys and nonces were checked independently with Python `cryptography`, with 0 mismatches. The hostile-key set is complete: every low-order and non-canonical point, on both roles and for every DH.

- Round 1, REQUEST_CHANGES: long-name vectors expected received components of 256 to 1,000 bytes to be saved, which contradicts 7.8. Passing them would push an engineer to drop the 255-byte check.
- Round 2, APPROVE: `beyondPathLimit` added, the reachable cases added, and `pathRejected` cases pinning 7.8 before 7.9. No expected name is over 255 bytes or contains a separator, NUL, `.` or `..`.

Notes for WP-1.3:
- the Rust wrapper must refuse nonce 2^64-1 itself and not rely on `snow`;
- the vector private keys stay in test resources only.

Checks:
- 102 unit tests pass.
- `--check` reports the files up to date.
- The style gate checked 30 files with no problems.
