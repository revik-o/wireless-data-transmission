# WP-1.2k: Vectors for the PROTOCOL revision "2026-12-23, WP-1.4a" (D-81)

- Owner agent: wdt-test-engineer
- Lane: E (exclusive; no engineer runs in A or B meanwhile)
- Path scope: `tools/vector-generator/`, `docs/protocol/vectors/`, `docs/protocol/schemas/` (only if a new vector member needs it)
- Tags: protocol
- Depends on: D-81
- Uncommitted work of WP-1.4a exists in `android/core/`. Do not touch it.

## Scope

PROTOCOL.md is the authority: revision note "2026-12-23, WP-1.4a", sections 1.3, 5, 6.2, 7.14, and the case lists in section 11.

1. Revision label, reference code and README of the generator follow the new text.
2. `records/records.json`: `chunkLength` 8,388,609 and 2^32 - 1 (violation), 8,388,608 for an unlisted entry (waits).
3. `records/stream-order.json`: unlisted DataSegment and ChunkEnd while a chunk is open; `segmentOffset` 1 and `chunkLength` 1 unlisted; new member `streamIndex` (default 1) with stream 0 cases.
4. `messages/json-rules.json` and `messages/error.json`: surrogate names, an `error` that is only lexically bad, new member `readableTransferIdentifier`.
5. `qr/codes.json`: `WDT://pair?` and `wdt://PAIR?` refused.
6. `transition_tables.json`, receiver (PROTOCOL.md 7.14, rule 3, D-81 point 10): copy `sourceLines` 23, 24 and 26 from PROTOCOL.md. Row 23 (`chunkStarted` in `deciding`, `waitingForSender`, `resuming`): keep `actions`, replace `next` with the branches "in waitingForSender or resuming" [`loseControl`] -> `waitingForSender` and "in deciding" [] -> `same`. Row 24 (`manifestBatch`), branch "otherwise": add `closeBatch*` before `finishIfComplete`. Sender rows do not change.
7. New cases in `reliability/`: `receiver-chunk-before-the-resume-request-starts-the-retention-time.json` and `receiver-chunk-before-the-last-resume-page-starts-the-retention-time.json` (chunk of a listed entry, own close, ignored `sessionClosed`, then `transferExpired`). Extend `receiver-chunk-before-the-decision-closes-its-session` (then `accepted`: no message, retention starts) and `receiver-manifest-completes-without-a-waited-entry` (data stream with a non-empty open batch).
8. Move `receiver-chunk-waits-for-an-unlisted-entry` and `receiver-manifest-completes-without-a-waited-entry` from `control-1` to a data stream (required).
9. Add the two conditions of rule 3 as invariants that the simulator checks after every step of every case: the sender has an open control session in `offering`, `resuming`, `sending`, `paused`, `cancelling`; the receiver has one in `resuming`, `receiving`, `paused`, and in `waitingForSender` has one or runs retention.

Expected values come from the specification and the reference code, never from the Kotlin or Rust output. If the text is ambiguous, stop and report.

## Acceptance

`python3 tools/vector-generator/generate_vectors.py --check`; `cd tools/vector-generator && python3 -B -m unittest discover -s tests -t .`; style gate clean on `tools/vector-generator`. The Rust and Kotlin suites are expected to fail until WP-1.3h and WP-1.4a follow; list which of their tests fail and why. Report under 20 lines: CHANGED PATHS, case counts per file before and after, commands, open questions.
