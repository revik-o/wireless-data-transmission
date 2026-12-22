# WP-0.7b: Reliability lab, storage faults, netem and trace_diff

- Owner agent: wdt-test-engineer
- Lane: E exclusive
- Path scope: `tools/transfer-lab/`, `tools/python-support/` (only if a shared helper is needed), `.github/workflows/reliability.yml`, `docs/testing/TRANSFER_RELIABILITY.md`, `docs/research/VERSION_BASELINE.md` (the actionlint row only)
- Tags: test
- Depends on: WP-0.7a2, WP-0.8a, committed
- Size estimate: M (capped at 1,500 changed lines). The Kotlin S3 traces and the Kotlin pairings are WP-0.7c.

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the review.

## Goal

Extend the L2 lab (`docs/testing/TRANSFER_RELIABILITY.md` section 5, L2) beyond the Phase 0 smoke scenario. The extension prepares Gate G1, which needs the network, process and storage scenarios that need no platform.

## Scope

1. Storage faults, with the Rust S3 prototype (`spikes/S3/desktop`) as the receiver:
   - a size-limited tmpfs for disk full (F-S1 in section 3.3);
   - a loop-mounted FAT32 image for the 4 GiB limit and the name rules (F-S3).
   - Rootless locally: run inside the lab's user and mount namespace (`unshare`). If a loop device needs privilege the rootless path lacks, the scenario reports `skipped` with the reason, never `passed`. CI runs it under sudo.
   - Write the scenarios in the committed scenario format.
   - The S3 prototype does not implement `fileTooLargeForDestination`. A scenario may expect the prototype's real behavior only where the brief of the prototype allows it. Otherwise mark the expectation as `pendingProductionEngine` in the scenario, so it is reported as `expectedFailure` and not hidden. Report which ones.
2. `tc netem` loss, reordering and jitter (F-N6). The kernel module `sch_netem` may be missing: then report `skipped` with the reason. Add one CI scenario with moderate loss and reordering.
3. `tools/transfer-lab/trace_diff.py` (section 6): align two traces of the same scenario and report the first divergence. Test it with fixture traces.
   - Two Rust traces work now. The Kotlin side arrives with WP-0.7c, and the trace schema is the same.
4. FU-63:
   - `PR_SET_PDEATHSIG`, so a SIGKILL of the lab does not orphan peers. Use `prctl` through ctypes in the child preexec path, or an equivalent stdlib approach.
   - The VERSION_BASELINE actionlint row gets sha256 `8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8`.
   - Lab README notes on `lab_privileged.sh`, `replay` and `soak`. If they are not implemented, say so plainly.
5. TRANSFER_RELIABILITY.md:
   - Section 5: rootless unshare, two veth pairs, Toxiproxy in the lab root.
   - Section 5, L1: replace "Evaluate turmoil" with the decision. Keep `wdt-simulation` and do not adopt turmoil now; Kotlin uses kotlinx-coroutines-test 1.11.0 virtual time with injected dispatchers (docs/research/simulation-layer.md, architect batch 6).
   - Section 6: the `s3-peer` event subset, error codes and `entryIndex`.

## Acceptance criteria

1. `cd tools/transfer-lab && python3 -B -m unittest discover -s tests -t .` passes.
2. `python3 tools/transfer-lab/transfer_lab.py selftest` passes.
3. `run --suite ci` passes locally. Each new scenario reports `passed`, `skipped` (with the reason) or `expectedFailure`. Never rerun a failing scenario: keep the seed and the traces and report them.
4. Running the lab leaves no `lab-` links and no mounts behind.
5. actionlint is clean, and the style gate is clean.

## Notes from the orchestrator

- Never touch the owner's display, session, emulators or adb.
- Report under 25 lines: CHANGED PATHS, scenario results (passed, skipped, expectedFailure, with reasons), commands with results.
