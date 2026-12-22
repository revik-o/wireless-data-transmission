# Reviews: WP-0.7b, reliability lab storage faults, netem and trace_diff

## wdt-code-reviewer (sonnet), round 1, 2026-12-22

VERDICT: REQUEST_CHANGES.

Blocking findings:
1. Step errors and unrun steps were reported inside I3. A pending I3 therefore masked a failed fault injection as `expectedFailure`.
2. The pending signature (deadline, nothing terminal) was indistinguishable from a lab bug, because no evidence showed that the fault was real.

Non-blocking findings:
- The `probe_netem` crash path.
- Stale pending markers were hidden.
- `execute()` was too large.
- The Toxiproxy unmount ran before the peers stopped.
- The step thread swallowed unexpected exceptions.

## Round 2 fixes (engineer)

- `decide_result` takes `run_problems`: step errors, unrun steps, fault-without-resume and failed fault evidence. These bypass `pendingProductionEngine`.
- New `faultEvidence` field (`lab_fault_evidence.py`):

  | Scenario | Evidence required |
  |---|---|
  | Insufficient space | Free bytes <= 1 MiB, plus a receiver `storageFailure` |
  | Disk full | `storageFailure` |
  | FAT32 | Output between 4 GiB - 1 MiB and 4 GiB - 1 byte, plus `storageFailure` |

- `pendingHeld` is reported.
- `execute()` is split, with `lab_evidence.py` extracted.
- `stop_all` now runs before the Toxiproxy unmount.
- Any exception in a step is recorded.
- 175 unit tests pass.

## wdt-code-reviewer (sonnet), round 2, 2026-12-22

VERDICT: APPROVE.

`storageFailure` comes only from `SpikeError::Storage` (open, write, sync and read paths in `spikes/S3/desktop/src/receiver.rs`). A startup failure cannot also satisfy the paired `destinationFull` or output-size evidence.

Non-blocking findings (FU-72):
- Disk-full should also check `destinationFull` before the release step.
- The FAT32 size window is first exercised by the CI sudo run. If that run fails, suspect the window first.

## Verification run (engineer, run once after the round 2 fixes, seed 1, rust-to-rust)

Report `20261222T040257-441213`. The JSON reports, peer logs and traces of the storage scenarios were kept by the orchestrator in the scratchpad (`wp07b-evidence/`).

| Scenario | Pairing | Seed | Result | Invariants or reason | Seconds |
|---|---|---|---|---|---|
| network-link-flap-smoke | rust-to-rust | 1 | passed | I1 passed, I2 notApplicable, I3 passed, I4 passed (partial), I5 passed, I6 passed | 52.3 |
| network-moderate-loss-and-reordering | rust-to-rust | 1 | passed | I1 passed, I2 notApplicable, I3 passed, I4 passed (partial), I5 passed, I6 passed | 10.7 |
| storage-disk-full-then-space-released | rust-to-rust | 1 | expectedFailure | I1 passed, I2 notApplicable, I3 failed, I4 passed (partial), I5 passed, I6 failed; I3 pending: the prototype reconnects in a loop while the disk is full and re-sends its window every time instead of pausing; I6 pending: the prototype writes no transferPaused event with a reason while the destination is full | 13.4 |
| storage-fat32-file-over-4-gib | rust-to-rust | 1 | skipped | requires fat32Image: a FAT32 image cannot be created and loop-mounted here, a loop device needs real root (mount -t vfat -o loop   exited with 32: mount:  failed to setup loop device for ) |  |
| storage-fat32-name-rules | rust-to-rust | 1 | skipped | requires fat32Image: a FAT32 image cannot be created and loop-mounted here, a loop device needs real root (mount -t vfat -o loop   exited with 32: mount:  failed to setup loop device for ) |  |
| storage-insufficient-space-at-start | rust-to-rust | 1 | expectedFailure | I1 notApplicable, I2 notApplicable, I3 failed, I4 failed (partial), I5 passed, I6 failed; I3 pending: the prototype has no transfer decision and never reaches a terminal state on a full destination; I4 pending: the prototype keeps both peers alive until the lab kills them; I6 pending: the prototype ends neither side in a terminal state | 30.2 |

The S3 prototype has two bugs on a full destination: it never reaches a terminal state, and after space is released it re-sends about 5.6 times the payload (1,442,840,576 bytes against a limit of 301,989,888). The prototype is a throwaway spike. The production engine must get both right, which the WP-1.x engine briefs carry (FU-72).
