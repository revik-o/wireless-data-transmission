# WP-1.2o: conformance vectors for D-85

- Owner agent: wdt-test-engineer
- Lane: E (exclusive)
- Path scope: `tools/vector-generator/`, `docs/protocol/vectors/`; the count pins of the message runners in `desktop/crates/wdt-protocol/tests/` and `android/core/` are changed by the lane engineers afterwards
- Tags: protocol
- Depends on: D-85, PROTOCOL.md revision "2026-12-24, FU-103". Pushed together with the documents and the pins.

## Scope (PROTOCOL.md 7 item 5, 7.3, 7.5, 7.6, 7.12, 7.13, 7.14, 8, 11 items 4 and 12)

1. `transition_tables.json` follows the changed rows: sender 3, 6, 21, 28, 36, 37, 38, 40, 49; receiver 20; and any row of the completed-instead-of-expired rule.
2. Seven sequences change: `sender-receiver-storage-pause-resends-after-continue`; `sender-cancel-answered-with-transferNotFound`, `sender-cancel-meets-transferCompleted`, `sender-cancel-with-a-session-and-crossing-answer`, `sender-cancel-without-a-session-then-connects`; `sender-clipboard-sync-turned-off`, `sender-clipboard-restart-cancels-with-superseded`.
3. The 13 sequences that answer commits out of order (list in the review of WP-1.2m round 3 and in the report on FU-103) get the missing answers. Then the walk enforces the order of every commit in both roles.
4. New sequences of section 11 item 12, "Waits (D-85)": one for each wait that had no end, and for each rule S4 to S7, T2 and N3.
5. The walk enforces, as far as it can see it, that no sequence leaves a wait open that the table of 7.14 rule 6 says must have ended.
6. `messages/`: B1 to B5 of `docs/plan/reviews/WP-1.4a4.md` part 2 (section 11 item 4).
7. The README, with the six files that gained commit answers in WP-1.2m amendment 2.

A changed or new expected value is derived twice, from the tables and by reading 7.14. The report names every changed output of an existing sequence.

## Acceptance

As WP-1.2m: one-rule proof for invalid cases, one planted defect per new rule and sequence, `--check`, generator tests, style gate; the failing Rust and Kotlin cases by file (expected: count pins only). Report under 22 lines.
