# Reviews: WP-0.7b-fix, netem scenario without a seed

## wdt-code-reviewer (sonnet), 2026-12-22

VERDICT: APPROVE.

Verified:
- A failed injection still ends in `error`, because `tc qdisc add` raises.
- `netemSeed` is not a required capability, so a missing seed option never skips or passes the scenario. A missing tc or kernel module still gives `skipped` with a reason.
- Unseeded runs still inject delay, jitter, loss and reordering; only `seed N` is dropped.
- The report records `netemSeeded: false` with a reason, and the summary has a "Netem without a seed" section.
- Tests cover both probe outcomes and both command lines.
- 184 unit tests pass, and the style gate is clean.

## Engineer checks

- Selftest passed.
- One local `run --suite ci` (seed 1): smoke and netem passed; both storage scenarios ended `expectedFailure`; FAT32 was skipped because there is no loop device here.
- The CI push is the proof for the runner's tc.
