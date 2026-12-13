# Transfer reliability lab

Status: design. `wdt-test-engineer` builds it in WP-0.7 and grows it in WP-1.12, WP-2.11, WP-3.9 and WP-8.2. What it must prove: `docs/testing/TRANSFER_RELIABILITY.md`.

## Layout

```
tools/transfer-lab/
  transfer_lab.py       command line: list, run, replay, soak
  lab_namespaces.py     namespaces, veth pair, addresses, link and route control
  lab_faults.py         Toxiproxy client, netem, nftables or iptables drops
  lab_peers.py          start, stop, kill, freeze, thaw and restart wdt-cli and jvm-peer
  lab_storage.py        tmpfs limits, FAT32 images, unmount and remount, permissions, source changes
  lab_invariants.py     checks for I1 to I6
  lab_reports.py        JSON report per run, Markdown summary
  lab_privileged.sh     the only script that runs with sudo: loop mounts and kernel modules
  trace_diff.py         aligns two traces and prints the first divergence
  device_campaign.py    guided real-device campaign for the owner (adb and wdt-cli)
  scenarios/*.json      one scenario per file
```

Python 3 standard library only. The style gate applies: no comments, full names. One responsibility per module.

## Commands

```
python3 tools/transfer-lab/transfer_lab.py list
python3 tools/transfer-lab/transfer_lab.py run --suite ci
python3 tools/transfer-lab/transfer_lab.py run --scenario network-short-outage --pairing kotlin-to-rust --seed 7
python3 tools/transfer-lab/transfer_lab.py replay lab-reports/<run identifier>
python3 tools/transfer-lab/transfer_lab.py soak --hours 12
python3 tools/transfer-lab/trace_diff.py <first trace> <second trace>
python3 tools/transfer-lab/device_campaign.py --checkpoint H1
```

## Privileges

- Workstation: rootless by default. The runner re-executes itself in a new user, network and mount namespace (`unshare --user --map-root-user --net --mount`), creates one child network namespace per peer, and joins them with a veth pair. This needs unprivileged user namespaces, which most distributions allow, including Arch with its default kernel.
- Loop-mounted FAT32 images and loading `sch_netem` need real root. The runner calls `sudo -n tools/transfer-lab/lab_privileged.sh <action>` and reports the scenario as `skipped: needs sudo` when that fails. The owner may allow exactly that script in sudoers.
- CI runs the whole lab with sudo and real network namespaces. GitHub-hosted kernels may lack `sch_netem`; those scenarios report `skipped: netem unavailable`. A skipped scenario never counts as passed.

## Scenario format

One JSON file per scenario. JSON has no comments, so `description` explains the scenario. `scenarios/network-short-outage.json` is the reference example.

| Field | Meaning |
|---|---|
| `scenarioIdentifier` | Stable name, equal to the file name |
| `description` | What happens and what must hold |
| `failureIdentifiers` | Catalog IDs from TRANSFER_RELIABILITY.md section 3 |
| `suites` | Any of `ci` (every push, fast), `full` (pull requests into `main`, nightly), `soak` |
| `peerPairings` | Any of `kotlin-to-rust`, `rust-to-kotlin`, `rust-to-rust`, `kotlin-to-kotlin` (sender first) |
| `repetitions` | Runs per pairing, each with its own seed |
| `requires` | Capabilities such as `netem`, `sudo`, `fat32Image`; missing ones mean `skipped` |
| `dataset` | What is sent: `singleSparseFile`, `folderOfSmallFiles`, `mixedTree`, `namesInvalidOnWindows`, `growingFile`, and so on, with sizes and counts |
| `network` | Baseline conditions: latency, jitter, bandwidth, loss |
| `steps` | Ordered list of a `trigger` and an `action` |
| `deadlineSeconds` | The run fails if no terminal state is reached by then |
| `expectations` | `terminalState`, per-entry outcomes, `maximumResentBytes`, `maximumSecondsToContinueAfterRecovery`, and the invariants to check |

Triggers: `atProgressPercent`, `afterSeconds` (after the previous step), `onTraceEvent` (with an event name and optional field values).

Actions:

- Network: `linkDown`, `linkUp`, `changeAddress`, `blackholeStart`, `blackholeStop`, `resetConnections`, `setLatency`, `setBandwidth`, `setLoss`, `setReordering`, `blockMulticast`, `isolateClients`.
- Processes: `killSender`, `killReceiver`, `restartSender`, `restartReceiver`, `freezeSender`, `thawSender`, `freezeReceiver`, `thawReceiver`.
- Storage: `limitFreeSpace`, `releaseFreeSpace`, `unmountDestination`, `remountDestination`, `removeDestinationFolder`, `revokeDestinationAccess`, `restoreDestinationAccess`, `appendToSourceFile`, `deleteSourceFile`, `lockSourceFile`.
- Peers in test builds: `applyFaultPlan` (for example corrupt one chunk on one stream).

## Invariant checks

| Invariant | Check |
|---|---|
| I1 | BLAKE3 tree digest of the source as listed equals the destination; no final file without a verified journal record |
| I2 | After crash steps, every chunk the sender's trace shows as acknowledged is present and valid on the receiver |
| I3 | Terminal state before the deadline without user actions; re-sent bytes and time to continue within the expectations |
| I4 | Open files, sockets and threads of each peer back to the baseline after the terminal state; no stray `.wdtpart` files |
| I5 | Canary files in the destination unchanged; every created path inside the destination root; no links followed |
| I6 | Exactly one terminal trace event per side, and both sides agree |

## Reports

`lab-reports/<run identifier>/` (ignored by git): `report.json`, both traces, peer logs, file listings and the seed. `summary.md` lists every scenario, pairing and result, including skips with reasons. CI attaches the summary and the artifacts of failed runs.

## Rules

- Never wait with fixed sleeps for synchronization. Use triggers on progress or trace events, always with a deadline.
- A failing scenario is never retried in the same run. Keep the seed and the artifacts, and report it as a bug.
- Scenario identifiers are stable. Renaming one means updating the references in TRANSFER_RELIABILITY.md.
