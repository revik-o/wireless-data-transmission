# WP-0.7a2: Reliability lab: namespaces, Toxiproxy, runner, I1 to I6 checker, schemas, smoke scenario in CI

- Owner agent: wdt-test-engineer
- Lane: E exclusive
- Path scope: `tools/transfer-lab/`, `.github/workflows/reliability.yml`
- Tags: reliability
- Depends on: WP-0.7a (42e4030), committed
- Size estimate: L (under 1,500 hand-written changed lines; stop and report before that)

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the reviews.

## Goal

The Phase 0 exit criterion of `docs/testing/TRANSFER_RELIABILITY.md` section 9: the lab starts two peers in network namespaces, runs one smoke scenario with the S3 prototype (`spikes/S3/desktop`, `s3-peer`, resume and trace from WP-0.7a) in CI, and the trace schema and scenario format are committed.

This is the second half of the original WP-0.7a brief (`docs/plan/work-packages/WP-0.7a.md`, "original text"). WP-0.7b keeps FAT32 images, netem, `trace_diff.py` and the Kotlin traces.

## Scope

- Network topology: two veth pairs (sender to lab root, lab root to receiver), with Toxiproxy in the lab root namespace. Update the lab README, which describes one veth pair.
  - Locally (no passwordless sudo on this machine): rootless setup. Run `unshare --user --map-root-user --net --mount`, pin each peer's namespace with a helper process, and enter it with `nsenter --net=/proc/<pid>/ns/net`. Use tmpfs mounts inside the lab's mount namespace.
  - In CI (Ubuntu 24.04 restricts unprivileged user namespaces): the same code path under `sudo` with `unshare --net --mount`. One code path with a privilege switch, not two implementations.
- Toxiproxy v2.13.0 `toxiproxy-server-linux-amd64`, sha256 `bf529e8bb9a05cd293f45a3f1d0aa66ff9469680dcdca7e0ebeae21f1b83de89` (from the GitHub release API; check it against VERSION_BASELINE.md). Fetch with `curl --proto '=https' --proto-redir '=https'`, verify the checksum, and cache it outside the repo.
- Process control: start, stop, kill and restart a peer inside its namespace with timeouts. Every process the lab starts is stopped by pid on exit, including on failure.
- Traces: peers write JSON lines (`--trace`). The lab reads them after the run, or through a FIFO with blocking reads; no polling sleeps.
- Scenario format: JSON, starting from the existing `scenarios/network-short-outage.json`, validated by a small schema validator, with a seed field.
- The trace schema (section 6) as a committed schema file, matching what `s3-peer` writes. Report any difference from section 6.
- Invariant checker for I1 to I6, from traces and files on disk.
  - I1 is a byte-for-byte compare against the generated payload.
  - An invariant the prototype cannot exercise (no journal, no crash recovery, no resource sampling) is reported as "not applicable", never as passed.
- JSON and Markdown reports: result, invariant results, timings, seed and trace paths.
- Runner: `python3 tools/transfer-lab/transfer_lab.py run --suite ci`.
- Smoke scenario: link down and up through Toxiproxy during a large file. Size it for a run of a few minutes in CI. The cut must land after acknowledged data, so that the transfer resumes.
- Negative self-test: the same scenario with `--disable-resume` must fail with a report that names the violated invariant. The self-test passes when it fails.
- `.github/workflows/reliability.yml`: build `s3-peer`, run `--suite ci` and the self-test, and upload the reports.
  - Keep `permissions: contents: read`, SHA pins and no secrets.
  - Push path filters: the workflow, `tools/transfer-lab/**` and `spikes/S3/desktop/**`.

## Acceptance criteria

1. `--suite ci` passes locally (rootless) and in CI (the orchestrator checks CI).
2. The negative self-test passes: the disabled-resume run fails, naming the invariant.
3. Unit tests: the scenario validator, each of I1 to I6 with a passing and a failing trace fixture, and the report writer. Command: `cd tools/transfer-lab && python3 -B -m unittest discover -s tests -t .`.
4. Both schemas are committed, and the README documents them, the topology and setup (local and CI), and the commands.
5. A failing run keeps its seed and traces.
6. The style gate is clean on `tools/transfer-lab`, and actionlint is clean.

## Notes from the orchestrator

- Never change the owner's real interfaces, firewall or routing. Everything stays inside namespaces you create.
- Known gaps from WP-0.7a: no final digest acknowledgement (avoid cutting at completion in the smoke scenario), in-memory resume position, connections not arbitrated.
- Prove any concurrency fix under parallel load (lesson from WP-0.7a).
- Report under 35 lines: CHANGED PATHS, commands with results, the CI-only parts, and SHARED FILE CHANGES PROPOSED (CLAUDE.md command row, TRANSFER_RELIABILITY.md).
