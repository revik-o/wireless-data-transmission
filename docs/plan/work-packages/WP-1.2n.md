# WP-1.2n: shared cases that WP-1.3k showed to be missing

- Owner agent: wdt-test-engineer
- Lane: E (exclusive)
- Path scope: `tools/vector-generator/`, `docs/protocol/vectors/`
- Tags: protocol
- Depends on: WP-1.3k in the working tree (may be read and run, not changed). The revision label stays.

## Scope

New cases only, no existing value changes. Findings in `docs/plan/reviews/WP-1.3k.md`.

1. `resume/report-checks.json`: B1a, B1b (both variants), B1c, B1d, and an entry with a lower restart count that still counts for the page order.
2. `messages/resumeState.json`: B1e, B1f, B1g.
3. `messages/transferOffer.json`: B2 (10,000 items with 9,999 and 10,000 entries, `image` with two items and 1 entry, `image` with a folder and 1 entry), and an `image` offer with 1 item and 2 entries.
4. The path file: a multi-byte path over 4,096 bytes with fewer than 4,096 characters, and `" a "` unchanged.
5. `messages/chunkAcknowledgementBatch.json`: 32 ranges valid, 33 invalid, if the schema says so (N6).
6. README counts.

## Acceptance

Each case breaks exactly one rule, or is honest. The defects named in B1, B2, N4 and N6 are planted in a scratch copy of the Rust crate (`~/.cache/wdt-wp12n`) and each is caught by a shared case; the count pins of the Rust runners are not yours, name the new counts. `generate_vectors.py --check`, the generator tests, style gate. Report under 15 lines.
