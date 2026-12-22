# Reviews: WP-1.2e, remaining conformance sets

What changed:
- `transition_tables.json`:
  - the FU-77 rows: stall-out after 3 stalls, the pause/continue cap of 60 per 60 s, and the stale sender pause on a repeated offer;
  - `growthStep`;
  - the WP-1.2e rows: the size sum through `entryRestart`, repeated batches giving no output, `closeBatch` all-or-nothing, and the `chunkStarted` `wait`.
- `walk_ledger` facade over `ledger_*` modules. It computes the pause rate, the stall count, write counts, growth, the size-sum guards, "no new entry" and chunk dispositions from the steps.
- The durability log drops chunks on restart, progress loss and part deletion.
- Vectors:
  - `reliability/`: about 135 sequences, covering every table row, growth included;
  - scenarios: pairing, trust, phoneAlerts, answers (driver answers per 7.3 step 8 and D-35), and more discovery and clipboard cases;
  - `resume/journal-digests.json` with real BLAKE3.
- Architect: PROTOCOL.md revision "2026-12-22, WP-1.2e" and D-78 notes p to v:
  - size-sum branches;
  - repeated batches;
  - write counts clear at the verification commit, `compare` only after the commit, `closeBatch` pauses at 3, and `chunkStarted` `wait`;
  - trust removal, and a reset that deletes all trust and invalidates tokens;
  - half-open periods;
  - phone command checks;
  - after a crash, "verified means committed";
  - a valid pairing token skips the rate limit;
  - the trust-store name is shown in the UI;
  - re-hashing resumed shared-storage entries is an accepted risk (owner question Q-66).
- FU-77 (84241d8) was reviewed through this WP.
- Size: about 700 lines of logic and tests, within the cap. The rest are case tables.

## wdt-code-reviewer (opus)

Round 1, REQUEST_CHANGES:
- untracked files;
- the phone alert state ignored the switches;
- a write-failure count could never reach 3 through flushes, so a storage failing every flush looped forever (fixed in the spec);
- two README claims were wrong;
- DRY and dead code.

Round 2, REQUEST_CHANGES: the relaxed durability check let an acknowledgement pass after the chunk's data was dropped. The reviewer reproduced it.

Round 3: APPROVE. The reproduction is rejected now.

## wdt-security-reviewer (opus)

Round 1, REQUEST_CHANGES:
- the 256-address trusted spoof case was missing;
- no vector checked `remoteKeyMismatch` or the initiator key check, so a MITM went undetected;
- the reset case did not check the trust store, and the spec did not say a reset deletes trust.

Non-blocking findings, all adopted:
- the valid-token rate-limit bypass;
- `chunkStarted` `wait`;
- strict expectations;
- the UI name rule;
- the phone-role case.

Round 2: APPROVE.

Security review fixes were confirmed by the orchestrator:
- 195 tests pass;
- `--check` reports the files up to date;
- the style gate checked 37 files with no problems;
- no untracked files.

Open before WP-1.10 (FU-78):
- whether the device closes the control session after a terminal answer;
- what a user cancel of a pending clipboard request sends;
- when `presenceStatus` is sent on the device's own initiative;
- the pairing session on reset gets only `error untrustedPeer` plus close: state it in 4.3.

Not checked yet, as the README says: the content of continuation outputs, the `schedule` stream choice, and a vector for counts cleared when a storage pause lifts.
