# WP-0.7a: S3 prototype resume and trace writing (first half of the reliability lab foundation)

Split on 2026-12-22. The S3 prototype had no resume at all, so building it took about 1,100 lines. This WP is now the Rust half: resume, reconnect, the `--disable-resume` switch and JSON-lines trace writing in `spikes/S3/desktop/`. The Python lab, its schemas, the smoke scenario and the workflow move to WP-0.7a2. The original text follows for the record.


- Owner agent: wdt-test-engineer
- Lane: E exclusive
- Path scope: `tools/transfer-lab/`, `spikes/S3/desktop/` (trace writing and a resume switch only), `.github/workflows/reliability.yml`
- Tags: reliability
- Depends on: WP-0.5 (all parts), WP-0.S3, committed
- Size estimate: L (under 1,500 hand-written changed lines; stop and report before that)

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the reviews.

## Goal

The Phase 0 exit criterion of `docs/testing/TRANSFER_RELIABILITY.md` section 9: the lab starts two peers in network namespaces, runs one smoke scenario with the S3 prototype in CI, and the trace schema and scenario format are committed.

WP-0.7b follows with the rest of WP-0.7 in MASTER_PLAN.md: FAT32 loop images, optional netem, `trace_diff.py`, the Kotlin S3 peer traces and the remaining scenario types. The `turmoil` and `kotlinx-coroutines-test` evaluation goes to `wdt-researcher` separately. Do not do those parts here.

## Scope

- `tools/transfer-lab/`, as its `README.md` describes. Read it first; where this brief and the README differ, follow the README and report the difference.
  - Network setup: two network namespaces joined by a veth pair, with Toxiproxy between the peers. A command creates and removes the setup idempotently. Run it with sudo only where the README says, never on the owner's own network interfaces.
  - Process control: start, stop, kill and restart a peer inside its namespace, with timeouts. Every process the lab starts is stopped by pid on exit, including on failure.
  - Storage: a tmpfs receive folder per peer.
  - Scenario format: JSON (the existing `scenarios/network-short-outage.json` is the starting point), validated against a schema committed in the lab, with a seed field.
  - Invariant checker for I1 to I6 (section 1), working from the peers' traces and the files on disk. An invariant that this prototype cannot exercise is reported as "not applicable", never as passed.
  - JSON and Markdown reports: per scenario the result, invariant results, timings, seed and the paths of traces.
  - Runner: `python3 tools/transfer-lab/transfer_lab.py run --suite ci`, the command in CLAUDE.md.
- The JSON-lines trace schema of section 6, committed as a schema file in the lab. The Rust S3 prototype peers in `spikes/S3/desktop/` write it.
  - Add a switch that disables resume in the prototype (a CLI flag), used only by the negative test.
- Smoke scenario: link down and up (Toxiproxy) during a large file transfer, Rust S3 peer to Rust S3 peer. Size the file so the CI run finishes in a few minutes.
- `.github/workflows/reliability.yml`: replace the placeholder with a job that builds the S3 peers and runs `--suite ci`, uploading the reports as artifacts.
  - Keep `permissions: contents: read`, SHA pins, no secrets, and path filters on push: the workflow, `tools/transfer-lab/**`, `spikes/S3/desktop/**`.
  - Pin Toxiproxy with a checksum. The VERSION_BASELINE.md row exists.

## Acceptance criteria

1. `--suite ci` passes locally and in CI with the smoke scenario. Report the local run, and the orchestrator checks CI.
2. With resume disabled, the smoke scenario fails with a readable report that names the violated invariant. A lab self-test runs this negative case: it is expected to fail, and the self-test passes when it does.
3. Unit tests for the scenario validator, the invariant checker (each of I1 to I6 with a passing and a failing trace fixture) and the report writer. Command: `cd tools/transfer-lab && python3 -B -m unittest discover -s tests -t .`.
4. The trace schema and the scenario schema are committed, and the README documents both and the setup steps.
5. A failing run keeps its seed and traces (CLAUDE.md: never rerun until green).
6. The style gate is clean on `tools/transfer-lab` and `spikes/S3/desktop`. The S3 desktop `cargo test`, clippy and fmt pass. actionlint is clean.

## Notes from the orchestrator

- Namespaces need root.
  - On this machine, use `sudo` only for `ip netns` and veth commands, and only if it works without a password prompt. If it does not, run the network part only in CI, run everything else locally, and report that.
  - Never change the owner's real interfaces, firewall or routing.
- Report under 35 lines: CHANGED PATHS, commands with results, the CI-only parts, and SHARED FILE CHANGES PROPOSED (CLAUDE.md command row, TRANSFER_RELIABILITY.md if the schema differs).
