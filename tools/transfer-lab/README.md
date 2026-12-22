# Transfer reliability lab

Status: WP-0.7b. It runs the Rust S3 prototype peers (`spikes/S3/desktop`, `s3-peer`) rust-to-rust through Toxiproxy, with storage faults (size-limited tmpfs, loop-mounted FAT32 image), netem loss, jitter and reordering, and `trace_diff.py`. WP-0.7c adds the Kotlin S3 traces and pairings; WP-1.12, WP-2.11, WP-3.9 and WP-8.2 grow the scenarios. What it must prove: `docs/testing/TRANSFER_RELIABILITY.md`.

## Layout

```
tools/transfer-lab/
  transfer_lab.py       command line: list, run, selftest, fetch-toxiproxy; enters the lab namespaces
  lab_namespaces.py     two veth pairs, addresses, one pinned network namespace per peer
  lab_faults.py         Toxiproxy client (proxy, enable and disable, latency and bandwidth toxics)
  lab_actions.py        performs scenario actions (linkDown, linkUp, limitFreeSpace, releaseFreeSpace)
  lab_netem.py          tc netem on both ends of the receiver link (loss, jitter, reordering)
  lab_capabilities.py   probes for netem, fat32Image and sudo; a missing one means skipped, with the reason
  lab_executables.py    finds tc, mkfs.vfat and other tools that live in sbin directories outside a user's PATH
  lab_commands.py       runs a command and raises with its output on failure
  lab_parent_death.py   starts every child with PR_SET_PDEATHSIG, so a killed lab leaves no orphans
  lab_trace_alignment.py, trace_diff.py   the first divergence between two traces
  lab_toolchain.py      downloads and checksum-verifies Toxiproxy (toxiproxy.lock.json), cached outside the repository
  lab_processes.py      start and stop processes by pid, FIFO trace reader
  lab_steps.py          scenario triggers and actions
  lab_observations.py   thread-safe view of both traces for triggers
  lab_storage.py        tmpfs and loop-mounted FAT32 receive folder, canary files
  lab_payload.py        the generated payload of the S3 prototype
  lab_invariants.py     checks for I1 to I6
  lab_scenarios.py, lab_schema.py   scenario loading and a small JSON schema validator
  lab_runner.py         one scenario run, pairings and repetitions
  lab_evidence.py       trace readers, the evidence of a run, and its findings
  lab_fault_evidence.py proof that the injected fault was real (see `faultEvidence`)
  lab_reports.py        report.json and summary.md
  schemas/              scenario.schema.json and trace.schema.json
  scenarios/*.json      one scenario per file
  tests/                unit tests
```

Not implemented, and not planned before the phase named in TRANSFER_RELIABILITY.md: `lab_privileged.sh` (there is no separate privileged setup script; the one code path switches to `sudo` by itself, see below), the `replay` command (a failed run is reproduced by running the same scenario with the printed seed: `run --suite <suite> --scenario <identifier> --seed <seed>`), the `soak` command (WP-8.2) and `device_campaign.py` (WP-8.2).

Python 3.12 or newer, standard library only (`os.unshare`). The style gate applies: no comments, full names. One responsibility per module. Waiting for a condition and stopping a process come from `tools/python-support`.

## Commands

```
python3 tools/transfer-lab/transfer_lab.py list
python3 tools/transfer-lab/transfer_lab.py fetch-toxiproxy
python3 tools/transfer-lab/transfer_lab.py run --suite ci
python3 tools/transfer-lab/transfer_lab.py run --suite netem
python3 tools/transfer-lab/transfer_lab.py run --suite ci --environment ci
python3 tools/transfer-lab/transfer_lab.py run --suite full --scenario network-short-outage --pairing rust-to-rust --seed 7
python3 tools/transfer-lab/transfer_lab.py selftest
python3 tools/transfer-lab/trace_diff.py <left trace> <right trace> [--ignore-event <name>] [--ignore-field <name>]
cd tools/transfer-lab && python3 -B -m unittest discover -s tests -t .
```

Prerequisites: `cd spikes/S3/desktop && cargo build --release` (or `--peer-binary <path>`), `ip`, `nsenter`, `unshare`, `mount` and `curl`; `tc` (iproute2) and the kernel module `sch_netem` for the netem scenarios; `mkfs.vfat` (dosfstools) and real root for the FAT32 scenarios. `tc` and `mkfs.vfat` are found in `/usr/sbin` and `/sbin` even when the user's `PATH` lacks them. Options: `--output-directory` (default `lab-reports/` in the repository, ignored by git), `--seed` (overrides the scenario seed; repetition n uses seed + n). `--environment ci` (the reliability workflow passes it) lists every netem scenario as `localOnly` with the reason "netem scenarios run on the owner's workstation (Q-37)", without probing or touching `tc`; `localOnly` is neither passed, skipped nor failing. The default environment is `local`: run `run --suite netem` there before each promotion. The exit code is 1 when any scenario fails, errors or has an `unexpectedPass`; skipped scenarios (with the reason in the summary) never count as passed, and `expectedFailure` is reported as such.

## Setup, topology and privileges

```
 sender namespace            lab root namespace                  receiver namespace
 lab-s1 10.77.1.2/24 <--veth--> lab-s0 10.77.1.1/24
                              Toxiproxy 10.77.1.1:7001 -> 10.77.2.2:4803
                              lab-r0 10.77.2.1/24 <--veth--> lab-r1 10.77.2.2/24
```

- The sender connects to the proxy; Toxiproxy reaches the receiver over the second veth pair. `linkDown` disables the proxy (open connections close, new ones are refused), `linkUp` enables it. The `network` block becomes latency toxics (both directions) and a bandwidth toxic on the sender-to-receiver direction (per connection, megabits converted to KB/s). `jitterMilliseconds`, `lossPercent` and `reorderPercent` become one `tc qdisc ... netem` on each end of the receiver's veth pair, so each direction is impaired once: delay and spread both equal the jitter, `reorder` uses a 50 percent correlation, and the seed of the scenario seeds the qdisc (the other end uses seed + 1). Older iproute2 (Ubuntu 24.04) has no `seed` option: a separate probe detects that, the scenario runs without a seed, and the report and summary record `netemSeeded: false` with the reason (the run is then not bit-reproducible); it is never skipped for that reason alone. Netem reorders only delayed packets, so `reorderPercent` needs `jitterMilliseconds`.
- `run` and `selftest` re-execute the script inside `unshare`, so every interface, mount and process of a run lives in throw-away namespaces and nothing touches the host's interfaces, firewall or routes. Creating the setup is idempotent: stale links are deleted first, and everything is removed on exit.
- Locally, no root is needed: `unshare --user --map-root-user --net --mount` (needs unprivileged user namespaces). Each peer's network namespace is pinned by a helper process (`os.unshare(CLONE_NEWNET)`) and entered with `nsenter --net=/proc/<pid>/ns/net`. The receive folder is a tmpfs mount inside the lab's mount namespace.
- In CI (Ubuntu 24.04 restricts unprivileged user namespaces) the same code runs under `sudo`, which switches to `unshare --net --mount` without the user namespace. The reliability workflow does this.
- Toxiproxy v2.13.0 (`toxiproxy-server-linux-amd64`) is downloaded with `curl --proto '=https'`, verified against the sha256 in `toxiproxy.lock.json` and cached in `$XDG_CACHE_HOME/wdt-transfer-lab` (default `~/.cache`). A mismatch deletes the download and fails.
- Every process the lab starts (peers, Toxiproxy, namespace holders) is started through a small launcher that sets `PR_SET_PDEATHSIG` to SIGKILL (`prctl` through ctypes, then `exec`, so the pid is the process's own), and is stopped by pid on exit, also after a failure and after SIGTERM, SIGHUP or SIGINT (handlers raise `SystemExit`, so the cleanup runs). A SIGKILL of the lab cannot be handled, but the kernel then kills every child, and the namespaces and mounts disappear with the last process. The kernel ties the signal to the thread that started the child: a process must be started from the main thread of the lab (all are today), or it dies when that thread ends. The script refuses to run when its network namespace holds any interface besides `lo`, whatever `WDT_TRANSFER_LAB_INSIDE` says.
- The verified Toxiproxy binary is copied into a tmpfs of the run, checked again and executed from there, so nothing on the host can replace it between check and use. The peers' output goes to log files continuously. A loop-mounted FAT32 image is a sparse file in the run folder, formatted with `mkfs.vfat -F 32` and mounted with `mount -o loop`; it is deleted after the run, so the artifact upload never carries it.

## Scenario format

One JSON file per scenario. JSON has no comments, so `description` explains the scenario. `scenarios/network-short-outage.json` is the reference example.

| Field | Meaning |
|---|---|
| `scenarioIdentifier` | Stable name, equal to the file name |
| `seed` | Base seed; repetition n uses seed + n. It derives the transfer identifier and is printed with every result |
| `description` | What happens and what must hold |
| `failureIdentifiers` | Catalog IDs from TRANSFER_RELIABILITY.md section 3 |
| `suites` | Any of `ci` (every push, fast), `full` (pull requests into `main`, nightly), `soak`, `netem` (owner's workstation only, Q-37) |
| `peerPairings` | Any of `kotlin-to-rust`, `rust-to-kotlin`, `rust-to-rust`, `kotlin-to-kotlin` (sender first) |
| `repetitions` | Runs per pairing, each with its own seed |
| `requires` | Capabilities `netem`, `sudo`, `fat32Image`; a probe runs once per run and a missing one means `skipped` with the probe's reason. Loss, jitter or reordering in `network` and a `fat32Image` in `storage` imply their capability, and the scenario still lists it |
| `storage` | Optional: the receive folder, `kind` `tmpfs` (default, the payload plus 64 MiB) or `fat32Image`, and its `sizeBytes` |
| `pendingProductionEngine` | Optional list of `invariant` and `reason`: checks the S3 prototype cannot meet. Only these invariants failing gives `expectedFailure`; any other failing invariant gives `failed`; all of them holding gives `unexpectedPass`, which fails the run until the marker is removed. A marker whose invariant now holds while others still fail is listed in the summary as stale. Step errors, steps that never ran, trace problems and failed `faultEvidence` give `failed` whatever is pending |
| `faultEvidence` | Optional list that proves the fault was real, checked outside the pending invariants so a lab or startup failure cannot pass as an expected failure: `traceEvent` (`role`, `event`, optional `reason`), `destinationFull` (`maximumFreeBytes` left on the destination after the run) and `outputSizeBetween` (`minimumBytes`, `maximumBytes` of the output file) |
| `peerOptions` | Optional: `disableResume`, `chunkMebibytes`, `streams`, `batchChunks`, `flush` |
| `dataset` | What is sent: `generatedPayload` (the S3 prototype's periodic payload, the only kind supported now), `singleSparseFile`, `folderOfSmallFiles`, `mixedTree`, `namesInvalidOnWindows`, `growingFile`, and so on, with `sizeBytes` |
| `network` | Baseline conditions: `latencyMilliseconds`, `bandwidthMegabitsPerSecond`, `jitterMilliseconds`, `lossPercent`, `reorderPercent` |
| `steps` | Ordered list of a `trigger` and an `action` |
| `deadlineSeconds` | The run fails if no terminal state is reached by then |
| `expectations` | `terminalState`, `terminalErrorCode` (the error code on the sender's terminal event, checked by I3), `requiredEvents` (role, event and reason that a trace must contain, for example a `transferPaused` with its cause, checked by I6), `maximumResentBytes`, `maximumSecondsToContinueAfterRecovery`, and the invariants to check |

Triggers: `atProgressPercent`, `afterSeconds` (after the previous step), `onTraceEvent` (with an event name and optional field values).

The full vocabulary is in `schemas/scenario.schema.json`; the runner implements `linkDown`, `linkUp`, `limitFreeSpace` (`freeBytes` of room left in the tmpfs destination, default 0, by remounting it with a smaller size) and `releaseFreeSpace` so far, and skips a scenario that uses another action, saying which. A scenario with a pairing other than `rust-to-rust`, a `requires` entry or another dataset kind is skipped too.

Actions:

- Network: `linkDown`, `linkUp`, `changeAddress`, `blackholeStart`, `blackholeStop`, `resetConnections`, `setLatency`, `setBandwidth`, `setLoss`, `setReordering`, `blockMulticast`, `isolateClients`.
- Processes: `killSender`, `killReceiver`, `restartSender`, `restartReceiver`, `freezeSender`, `thawSender`, `freezeReceiver`, `thawReceiver`.
- Storage: `limitFreeSpace`, `releaseFreeSpace`, `unmountDestination`, `remountDestination`, `removeDestinationFolder`, `revokeDestinationAccess`, `restoreDestinationAccess`, `appendToSourceFile`, `deleteSourceFile`, `lockSourceFile`.
- Peers in test builds: `applyFaultPlan` (for example corrupt one chunk on one stream).

## Trace schema

`schemas/trace.schema.json` describes one line of the JSON-lines trace of TRANSFER_RELIABILITY.md section 6, as `s3-peer --trace` writes it: `monotonicMilliseconds`, `epochMilliseconds`, `implementation`, `event` and the optional fields `transferIdentifier`, `entryIndex`, `chunkIndex`, `streamIndex`, `byteCount`, `availableBytes`, `reason`, `errorCode`, `attempt` and `delayMilliseconds`, with no other fields (so no file names). The peers write to a FIFO; the lab reads it with blocking reads, copies it to `<scenario>/<role>.trace.jsonl` and validates every line after the run. A line that breaks the schema fails the scenario. The prototype writes a subset of the section 6 events (see `spikes/S3/desktop/README.md`).

## Invariant checks

This version checks what the S3 prototype can show; an invariant it cannot exercise is `notApplicable`, never passed.

| Check | Now |
|---|---|
| I1 | Applies when the transfer completed: the output is compared byte for byte with the generated payload. Otherwise `notApplicable`, because the prototype writes in place and has no journal or staging |
| I2 | `notApplicable` unless a crash step ran (none yet); then every chunk the sender saw acknowledged must be valid in the destination |
| I3 | Every planned step ran (missing ones are named), a fault was followed by a resume or reconnect in the sender trace, terminal state (and `terminalErrorCode` when given) as expected before the deadline; re-sent bytes (sum of `chunkSent` minus the file size) and time from the last recovery step to the next `chunkSent` within the expectations |
| I4 | Partial: no `.wdtpart` or `.tmp` files and no peer that had to be killed (the summary marks it `partial`). Descriptors, sockets and threads are not sampled yet |
| I5 | Canary files unchanged, nothing but the output and the canaries in the destination, no links |
| I6 | Exactly one terminal event per side, as the last trace line, and both sides agree; every `requiredEvents` entry is in its trace |

The table below is the target for later versions.

## Invariant checks (target)

| Invariant | Check |
|---|---|
| I1 | BLAKE3 tree digest of the source as listed equals the destination; no final file without a verified journal record |
| I2 | After crash steps, every chunk the sender's trace shows as acknowledged is present and valid on the receiver |
| I3 | Terminal state before the deadline without user actions; re-sent bytes and time to continue within the expectations |
| I4 | Open files, sockets and threads of each peer back to the baseline after the terminal state; no stray `.wdtpart` files |
| I5 | Canary files in the destination unchanged; every created path inside the destination root; no links followed |
| I6 | Exactly one terminal trace event per side, and both sides agree |

## Reports

`lab-reports/<run identifier>/` (ignored by git): `report.json` and `summary.md` (every scenario, pairing, seed, result, invariant verdicts with details, timings and the paths of the traces, skips with reasons), and per run a folder `<scenario>-<pairing>-<repetition>/` with both traces, the peers' stdout and stderr. Failed runs keep all of it. CI uploads the whole folder as the artifact `reliability-reports`.

## Negative self-test

`transfer_lab.py selftest` runs the `selftest` suite: the smoke scenario with `--disable-resume` in the sender. The run must fail with I3 failed (the transfer cannot continue after the link drops); the self-test passes when it does and fails when the run passes or fails for another reason.

## Rules

- Never wait with fixed sleeps for synchronization. Use triggers on progress or trace events, always with a deadline.
- A failing scenario is never retried in the same run. Keep the seed and the artifacts, and report it as a bug.
- Scenario identifiers are stable. Renaming one means updating the references in TRANSFER_RELIABILITY.md.
