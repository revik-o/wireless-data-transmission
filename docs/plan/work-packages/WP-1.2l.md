# WP-1.2l: Vectors for the PROTOCOL revision "2026-12-23, FU-93" (D-82)

- Owner agent: wdt-test-engineer
- Lane: E (exclusive; no engineer runs in A or B meanwhile)
- Path scope: `tools/vector-generator/`, `docs/protocol/vectors/`
- Tags: protocol
- Depends on: D-82
- Uncommitted work of WP-1.4a2 exists in `android/core/`. Do not touch it.

## Scope

PROTOCOL.md is the authority: revision note "2026-12-23, FU-93", sections 4.3, 5, 6, 7.14, 8, 10, 10.1 and the case lists of section 11. Schemas do not change.

1. `transition_tables.json`, receiver: copy the source text of rows 23, 24 and 26 again. Row 23 (`chunkStarted`): states `waitingForSender` and `resuming`; actions `closeSession:abort/protocolViolation`, `loseControl`; no branches. Row 24 (`manifestBatch`), branch "otherwise": remove `closeSession:abort/protocolViolation*` and `closeBatch:ofClosedStreams*`. Add `deciding` with `chunkStarted` to `ignoredPairs`.
2. Generator: remove `ledger_early_chunks.py` and the `OF_CLOSED_STREAMS` handling; the ledger rejects `chunkStarted` for a refused record; adapt `test_own_close.py`. `FAILURE_BY_TYPE["deviceHello"]` applies only to a first record.
3. Change `receiver-chunk-before-the-decision-closes-its-session` and `receiver-manifest-completes-without-a-waited-entry`: the driver ends the session, the machine gets `sessionClosed`. New cases: two waiting streams; a control session ended by the driver in `resuming`.
4. New cases of section 11: first record (item 4), stream order wording (item 3), the 17th datagram of an address and the 513th in total (item 5), stream 0 in `deciding` (item 23), the peer text table (item 30). Item 31 is session-layer tests, no vector file.
5. Findings 1 to 4 of the code review in `docs/plan/reviews/WP-1.2k.md`, as far as they still apply after point 1, and the vectors README.

Expected values come from the specification and the reference code, never from Kotlin or Rust output. Ambiguous text: stop and report.

## Acceptance

`python3 tools/vector-generator/generate_vectors.py --check`; `cd tools/vector-generator && python3 -B -m unittest discover -s tests -t .`; style gate clean on `tools/vector-generator`. One planted defect per new rule and per compared field, caught of planted. Report under 20 lines: CHANGED PATHS, counts before and after, commands, defect result, which Rust and Kotlin tests now fail and why, open questions.
