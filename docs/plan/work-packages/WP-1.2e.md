# WP-1.2e: Remaining conformance sets (pairing, trust, phone alerts, growth, FU-77 rows, cases moved from 1.2c)

- Owner agent: wdt-test-engineer
- Lane: E exclusive
- Path scope:
  - `tools/vector-generator/`;
  - `docs/protocol/vectors/` (`reliability/`, `scenarios/`, `resume/`, `discovery/`, README status lines).
- Tags: protocol, security, reliability
- Depends on: WP-1.2c (584ddad), FU-77 (84241d8)
- Size estimate: L, capped at 1,500 changed lines of logic and tests. Case tables and generated data count as data. If part 1 and 2 already reach the cap, stop and report; the orchestrator splits.

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit.

## Scope

1. Tables and walker (PROTOCOL.md revisions "2026-12-22, WP-1.2c" and "2026-12-22, FU-77"):
   - encode the FU-77 rows in `transition_tables.json`:
     - the stall count, and retiring a stream after 3 stalls in a row;
     - the 60-per-60-s pause and continue cap with `limitExceeded`;
     - the receiver in `waitingForSender` clearing the sender's pause reasons on a repeated offer;
   - encode `growthStep` (the `growthWindow` timer restarts after every window).
   The completeness check must stay green.
2. `reliability/`:
   - item 12 growth: kept, rejected and discarded windows, a refused session, and sender row 51;
   - a stall-out after 3 stalls, and a reset by an acknowledgement;
   - the pause rate cap;
   - the cases moved from WP-1.2c:
     - item 26: lost storage that returns without lost progress;
     - item 22: a source change found after the last chunk; old-entry chunks and acknowledgements on a superseded session;
     - item 23: repeated batches after a resume; the size sum through an `entryRestart` that grows an entry;
     - item 21: a receiver-side pause that survives a reconnect;
     - item 12: a failure count cleared by a verified chunk.
3. Driver answers (item 24 and 7.3 step 8): one run just after expiry for each D-35 case, and the resume answers for completed, cancelled, failed and unknown transfers. Choose the vector set and format, and document it in the README.
4. `scenarios/`:
   - pairing (4.8) and trust and session purposes (4.3, 4.9; Q-64: trust from an offer covers transfers only until paired);
   - phone alerts (section 12, D-73: several phones, the alert-device list, SMS reply);
   - item 16: the `insufficientStorage` row of 7.11 step 4;
   - item 25: a cancel of a pending clipboard request;
   - item 5 discovery cases from FU-77: both caps at once, moves, the 256-address spoof, tie order, a goodbye from another address, and staleness after a move.
5. FU-76: the `resume/` journal states with real BLAKE3 digests (reuse `blake3_reference`), documented in the README.
6. Continuation checks: extend the walker to check the exact content of continuation outputs and which chunk `schedule` starts on which stream, if this fits the cap. Otherwise report the gap, and keep the README claims exact.

## Acceptance criteria

1. Every README item that 1.2c left as "pending WP-1.2e" is generated, or explicitly reassigned in your report with a reason.
2. The completeness check passes, and table row coverage is complete, row 51 included.
3. Regeneration is byte-identical, `--check` is clean, the style gate is clean, and the unit tests pass.

## Notes from the orchestrator

- Owner answers that apply: Q-63, Q-64, Q-65, D-73.
- Do not guess where PROTOCOL.md is ambiguous. List the case for the architect.
- Report in under 20 lines: CHANGED PATHS, counts per set, gaps, ambiguities, commands, and the line count of logic and tests separate from case tables.
