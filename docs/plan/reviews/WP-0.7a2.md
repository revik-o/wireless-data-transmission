# Reviews: WP-0.7a2, Reliability lab: namespaces, Toxiproxy, runner, I1 to I6 checker, schemas, smoke scenario in CI

## wdt-code-reviewer (sonnet), round 1, 2026-12-22

VERDICT: REQUEST_CHANGES.
Blocking findings, all fixed in round 2:
- **I3 could pass without the fault.** Unrun steps were not detected, an empty trace passed (with "re-sent -100 bytes"), and step-thread exceptions were swallowed. Now:
  - planned steps are compared with the step log;
  - a link or crash step requires `transferResumed` or `reconnectSucceeded`;
  - the `chunkSent` byte sum must cover the file;
  - step exceptions are reported.
- **SIGTERM left processes behind.** It left Toxiproxy and `s3-peer` running in an orphaned namespace (reproduced; the reviewer stopped the orphans by pid). SIGTERM, SIGHUP and SIGINT now raise SystemExit, so cleanup runs. The engineer proved it by sending SIGTERM to a running suite: exit 143, no process or link left. Tested.
- **Missing tests.** Added for `fetch_toxiproxy` (checksum mismatch, tampered cache), `TraceReader`, `ProcessRegistry`, `skip_reason`, `selftest_outcome` and both I3 fixes.

Non-blocking findings, all fixed:
- The lab refuses to run unless its network namespace holds only `lo` (no longer trusts an environment variable).
- Toxiproxy: a version-specific partial file, curl `--max-time` and `--retry`; the verified binary is copied into a per-run tmpfs, re-checked and executed from there.
- I5 wording; I4 is labelled "partial".
- `wait_for_listening` has a timeout; peer output is drained continuously; peers stop before the network teardown.
- The smoke scenario is 1 GiB (about 50 s).
- Python runs with `-B` under sudo; `.lab-cache/` is in `.gitignore`.

Not done: `PR_SET_PDEATHSIG` (a SIGKILL of the lab itself can still orphan peers).

## Orchestrator verification, round 2, 2026-12-22

- 74 unit tests OK.
- `run --suite ci` passed locally, rootless: I1, I3, I5 and I6 passed, I2 notApplicable, I4 partial, 50.1 s.
- No `lab-` links left on the host.
- The sudo path is CI-only and is proven by the first reliability workflow run.
