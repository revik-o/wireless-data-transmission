# WP-1.2q: conformance vectors for D-87

- Owner agent: wdt-test-engineer
- Lane: E (exclusive)
- Path scope: `tools/vector-generator/`, `docs/protocol/vectors/`
- Tags: protocol, security
- Depends on: D-87, PROTOCOL.md revision "2026-12-24, FU-111". Pushed together with the documents. Blocks WP-1.6 and WP-1.7.

## Scope, a closed list

1. The new revision string in every vector file.
2. `receiver-decision-insufficient-storage`: the sender has `senderTrust` `unknown`, so `availableBytes` is 0 (7.6 step 1).
3. `receiver-decision-insufficient-storage-at-the-safe-integer-maximum`: a paired sender; `availableBytes` stays 1000, `maximumParallelStreams` becomes 4.
4. `DecisionChecks` in `tests/field_content_checks.py` follows the rule: an unknown sender gets 0, a trusted one the measured value.
5. The vectors README, where it lists changes by revision.

6. Added after the review (E1): `maximumParallelStreams` 4 instead of 1 in the two scenario cases `clipboard-files-offer-with-too-little-storage` and `clipboard-image-offer-with-too-little-storage`, and the README sentence that says no other expectation changes.

Nothing else changes: no other check, sequence, clean-up or expected output. Anything else noticed is reported in one line for FU-110.

## Acceptance

- Two planted defects, both refused: an unknown sender that gets the measured value, and a trusted sender that gets 0.
- Apart from the revision string, only the two named sequences, `scenarios/clipboard.json` (item 6) and the README differ under `docs/protocol/vectors/`.
- `generate_vectors.py`, `--check`, the full generator tests, the style gate, `cargo test --workspace` and `:core:protocol:test :core:conformance:test` pass; count pins do not change.
- No git writes. Report under 12 lines.
