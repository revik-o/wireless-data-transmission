# WP-1.2m: conformance vectors for D-84

- Owner agent: wdt-test-engineer
- Lane: E (exclusive)
- Path scope: `tools/vector-generator/`, `docs/protocol/vectors/`
- Tags: protocol, security
- Depends on: D-84, PROTOCOL.md revision "2026-12-24, FU-100"
- Not pushed alone: Rust (WP-1.3k) and Kotlin (WP-1.4a4) follow, then everything is pushed together.

## Scope (PROTOCOL.md 6 rule 5, 7 item 3, 7.2, 7.3 steps 9 and 10, 7.6 to 7.8, 7.11 step 3, 7.13, 7.14, 8, 11 item 8)

1. `transition_tables.json`: sender rows `resumeState` last page and `chunkHashed` as in 7.14.
2. `chunkRejection`: 2^32-1 and 2^32 become 2^30-1 valid and 2^30 invalid; `chunkAcknowledgementBatch` gets the same two cases.
3. `resumeState` valid: partial entry at the count with a restart count only; a range ending at count-1; chunk 2^30-1. Invalid: repeated entry, descending entries, completed range at the count, failed range at the count, partial entry at the count with a range, chunk 2^30. "overlapping entry ranges", "touching entry ranges" and "a completed range and a failed range that overlap" break exactly one rule each afterwards.
4. `transferDecision` valid: both byte fields 2^53-1. `transferOffer` declined: `image` with 0 entries, `files` with 2 items and 1 entry; valid: `files` with 2 items and 2 entries.
5. New `resume/report-checks.json`: the driver's check of a page against the sender's journal, cases as listed in section 11 item 8, with one honest case for each rule (lower restart count, known outcome, a count below the journal).
6. `reliability/`: `sender-resume-lists-the-manifest-from-the-lowest-entry-without-an-outcome` without the early `startChunk`, plus a step with the batch. New sender sequences: five hashes, stale `chunkHashed`, known outcome reported partial, lower restart count, malformed in `resuming`. New receiver sequences: `requiredBytes` cap, a restart whose commit failed for storage.
7. `docs/protocol/vectors/README.md`: the new file and the changed counts.

The generator's reference rules get the new rules themselves, not hand-written results. Existing cases change only where this list says so; the report names every other changed value.

## Tests that prove something

Every invalid case breaks exactly one rule: prove it by switching that rule off in the reference and seeing only its own cases change. Plant one defect per new rule in a scratch copy under `~/.cache/wdt-wp12m` and report caught of planted.

## Acceptance

`python3 tools/vector-generator/generate_vectors.py --check`; `cd tools/vector-generator && python3 -B -m unittest discover -s tests -t .`; style gate on `tools/vector-generator`. Run the Rust and Kotlin vector tests once and list the cases that fail now, so that WP-1.3k and WP-1.4a4 know what they must close. Report under 25 lines.

## Amendment 1 (2026-12-24, after review round 1)

After the architect has settled S1, S2 and Q1 to Q3: add N1 to N8 of `docs/plan/reviews/WP-1.2m.md`, adapt `transition_tables.json` to the changed rows, and remove the repeated constants. The checkers named in N1 and N2 are planted defects that must fail. The revision label stays, because nothing with it was pushed.
