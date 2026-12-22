# Reviews: WP-1.2c, transfer state machine tables as data, reliability sequences, discovery and clipboard scenarios

What changed:
- `tools/vector-generator`:
  - `transition_tables.json`: the PROTOCOL.md 7.14 sender and receiver tables, transcribed row by row (data).
  - A completeness check that runs in the tests and in `main()`. It catches missing rows, unknown names, exits from terminal states, overlapping or identical guards, source-line mismatches and the Default exception lists.
  - A walker with exact timer cancels, monotonic clocks, no early or skipped timer fires, and a partial durability check.
- `reliability/`: 97 sequences covering every table row except growth row 51, which moves to WP-1.2e.
- `scenarios/discovery.json` (12 cases) and `clipboard.json` (16 cases, including the three `image` decisions).
- FU-75 trace case fixed; resume item 11 cases added.
- Architect answers in PROTOCOL.md (revision "2026-12-22, WP-1.2c") and D-78 notes g to k:
  - sender `journalCommitted`;
  - the Default `unexpectedMessage` lists;
  - `resuming` + `transferContinue`;
  - rows are disjoint;
  - row order is the output order;
  - `cancelTimer` only for running timers;
  - `streamProgress` on streams 1 to 3 only; a stalled stream re-queues its chunks and reopens; machine-closed sessions cancel their timer;
  - `growthStep`;
  - `checkPartialEntries` always issued;
  - a trusted peer evicts the oldest unknown peer;
  - item 12's later resume is a driver answer.
- Size: logic about 1,590 lines (over the 1,500 cap, accepted), plus 1,334 lines of case tables and the tables JSON. The WP was split at the cap; the rest is WP-1.2e.

## wdt-code-reviewer (opus)

Round 1, REQUEST_CHANGES:
- a stalled vector was missing its `startChunk`;
- a lingering `streamProgress` timer (a spec gap);
- the walker accepted missing cancels because every cancel was optional;
- impossible clocks: early fires, uptime going backwards, skipped fires;
- the clipboard "another fingerprint" case checked the wrong peer;
- missing AC2 cases, which the orchestrator moved to WP-1.2e.

Round 2: APPROVE. The reviewer's audit scripts now find no missing cancels and no clock defects.

## wdt-security-reviewer (opus)

Round 1, REQUEST_CHANGES: the `image` rows of the 7.11 step 4 decision table were missing, which is the clipboard-injection path under Q-64. The engineer added three cases:
- paired sender with sync on: accepted;
- sender trusted only from an offer: declined, nothing written;
- sync off: declined.

The orchestrator confirmed the cases are present and the tests pass. This is mechanical, so there was no extra round.

Non-blocking findings, filed as FU-77 for the architect before WP-1.2e:
- discovery rule 6 should define list entry identity, one entry per fingerprint, and which cap applies when both are hit;
- D-78 (k) overstates the flood protection; the honest reason is the spoofed goodbye;
- retire a data stream after 3 stalls in a row, or apply backoff, because a hostile receiver can cause endless re-sends;
- consider a rate cap on pause and continue toggles;
- document `localState.clipboardCache.transferCount`, which the engineer introduced.

The reviewer checked every reliability vector: there is no acknowledgement before its commit and flush, and no publish before the digest.

Checks:
- 139 unit tests pass.
- `--check` reports the files up to date.
- The style gate checked 32 files with no problems.
