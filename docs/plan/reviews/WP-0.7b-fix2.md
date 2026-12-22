# Reviews: WP-0.7b-fix2, netem scenarios run locally only (Q-37)

## wdt-code-reviewer (sonnet), 2026-12-22

VERDICT: REQUEST_CHANGES on one small item, then approved after the fix. The orchestrator confirmed the fix with grep and actionlint.

Blocking: the selftest step lacked `--environment ci`. Fixed. Both lab steps in reliability.yml now pass the flag.

Verified:
- `localOnly` applies only when the scenario needs netem and the environment is `ci`. It comes before the capability probe, and tc is never touched.
- Tests cover these cases:
  - netem in CI;
  - local runs unchanged;
  - a non-netem scenario unaffected;
  - loss settings without `requires` still `localOnly`;
  - the probe never called.
- `localOnly` is not a failing result and is not counted as passed.
- The modprobe and linux-modules-extra steps are gone.
- Docs and README state the rule.
- 197 unit tests pass; the style gate and actionlint are clean.

## Engineer checks

- Local `run --suite ci --environment ci`: smoke passed; both storage scenarios `expectedFailure`; FAT32 skipped, no loop device here; netem `localOnly`.
- Local `run --suite netem`: passed in 10.6 s.
