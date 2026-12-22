# WP-1.2a: Conformance vector generator and the stdlib-only vector sets

- Owner agent: wdt-test-engineer
- Lane: E exclusive
- Path scope: `tools/vector-generator/` (new), `docs/protocol/vectors/` (generated files and README status lines only), `.github/workflows/` (one workflow or job that regenerates and fails when stale, plus the generator's unit tests)
- Tags: protocol
- Depends on: WP-1.1, WP-1.1b, committed
- Size estimate: L, capped at 1,500 changed lines of generator code and tests. Generated vector files do not count. Split again if needed.

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the reviews.

## Split of WP-1.2 (MASTER_PLAN.md)

| WP | Scope |
|---|---|
| 1.2a (this WP) | Generator skeleton, plus the sets that need only the Python standard library |
| 1.2b | `digests/` (BLAKE3), `noise/` fixed-key handshakes and the hostile-key set, and `records/` with real ChunkEnd digests. Needs a crypto library choice (researcher). |
| 1.2c | `reliability/` sequences from the PROTOCOL.md 7.14 tables, encoded as data with a completeness check in CI (FU-74), and `scenarios/` |
| 1.2d | The `core/conformance` module (D-77) and the API 19 checks of FU-74. Lanes A and E. |

## Goal

`tools/vector-generator` is an independent generator, written from PROTOCOL.md alone, that produces the vector files listed in `docs/protocol/vectors/README.md`. In this WP it covers the sets below. WP-1.3 (Rust) and WP-1.4 (Kotlin) run these files.

## Scope

1. The generator: Python 3, standard library only, following the repo rules (no comments, full names, one responsibility per module, `tools/python-support` where useful). Command: `python3 tools/vector-generator/generate_vectors.py`, deterministic output with sorted keys and a fixed seed. Unit tests: `cd tools/vector-generator && python3 -B -m unittest discover -s tests -t .`
2. Sets in this WP, each as the README defines them:
   - `messages/`: one file per schema, every valid and invalid case in the README "Cases per schema" table, plus the JSON rules table (23 cases). Enforce `minimumUtf8ByteLength` and the maximum byte length yourself, because standard validators ignore them (PROTOCOL.md 1.2).
   - `qr/`: section 11 item 29, the 4.5 grammar and the local address rule of 4.6.
   - `paths/`: items 6 and 10, the 7.9 name mapping, including the bidi, reserved-name and case-collision rules.
   - `sas/`: item 2, RFC 5869 cases first, then handshake hash to code (`hmac` and `hashlib` are stdlib).
   - `trace/`: item 27, including the WP-1.1 security note: a valid `reason` on the wrong event is invalid.
   - `discovery/`: items 5 and 28, datagram payloads only; the caps and rates are `scenarios/` in 1.2c.
   - `resume/`: item 8, the `resumeState` pages and journal states that need no digests.
3. Each vector file records the PROTOCOL.md revision it was generated from. The README gets a status column: generated, or pending with the owning WP.
4. CI: a job regenerates the files and fails when they are stale or when the generator tests fail. Use the composite actions from WP-0.8b where they fit. Path filters cover `tools/vector-generator/**` and `docs/protocol/**`.
5. A schema self-check: every valid message vector validates against its schema and every invalid one fails. Write a minimal stdlib validator for the keywords the 37 schemas use, or report which keywords you cover. Do not add a dependency.

## Acceptance criteria

1. The generator unit tests pass. Regeneration is byte-identical on a second run.
2. Every case listed for these sets in the README exists. Show counts per set against the README.
3. The schema self-check passes on all generated message vectors.
4. actionlint and the style gate are clean.

## Notes from the orchestrator

- Where PROTOCOL.md is ambiguous for a case, do not guess. List it in the report: the architect answers before commit.
- Report under 25 lines: CHANGED PATHS, counts per set, the ambiguities, commands with results.
